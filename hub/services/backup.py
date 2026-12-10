"""Consistent disk-backed SQLite snapshots without blocking writers for a copy."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic

from services.common import ServiceError

REQUIRED_TABLES = {
    'events': {'id', 'timestamp', 'node_id', 'sensor', 'status', 'severity', 'confidence', 'message'},
    'devices': {'node_id', 'status', 'last_seen', 'capabilities'},
    'known_cards': {'card_uid', 'label', 'active', 'notes', 'created_at', 'last_seen'},
}


def inspect_backup(upload):
    with TemporaryDirectory(prefix='sentinel-inspect-') as directory:
        path = Path(directory) / 'upload.sqlite3'
        upload.save(path)
        try:
            conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
            try:
                conn.execute('PRAGMA trusted_schema=OFF')
                conn.execute('PRAGMA query_only=ON')
                integrity = conn.execute('PRAGMA quick_check(1)').fetchone()
                if not integrity or integrity[0] != 'ok':
                    raise ServiceError('invalid_backup', 'The SQLite integrity check failed.', 422)
                tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                missing = []
                counts = {}
                for table, required in REQUIRED_TABLES.items():
                    if table not in tables:
                        missing.append(table)
                        continue
                    columns = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')}
                    if not required.issubset(columns):
                        missing.append(table)
                        continue
                    counts[table] = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                return {'integrity': 'ok', 'compatible': not missing, 'missing_or_incompatible': missing,
                        'counts': counts, 'size_bytes': path.stat().st_size}
            finally:
                conn.close()
        except sqlite3.Error:
            raise ServiceError('invalid_backup', 'The file is not a readable SQLite snapshot.', 422) from None


def create_backup(store, *, timeout_seconds=15):
    directory = TemporaryDirectory(prefix='sentinel-backup-')
    path = Path(directory.name) / 'snapshot.sqlite3'
    deadline = monotonic() + timeout_seconds

    def progress(_status, _remaining, _total):
        if monotonic() > deadline:
            raise ServiceError('backup_timeout', 'The database is busy. Please retry the backup.', 503)

    try:
        with store.connection() as source:
            destination = sqlite3.connect(path)
            try:
                source.backup(destination, pages=128, progress=progress, sleep=.01)
                if destination.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise ServiceError('backup_failed', 'The snapshot failed its integrity check.', 503)
            finally:
                destination.close()
        return path, directory.cleanup
    except BaseException:
        directory.cleanup()
        raise
