"""Bounded notification outcomes without message or credential storage."""
from datetime import datetime, timezone
import re
from database.db import db_cursor
from services.common import ServiceError, integer, iso


def record_delivery(status, reason):
    with db_cursor() as cur:
        cur.execute('INSERT INTO notification_delivery (status,reason,recorded_at) VALUES (?,?,?)',
                    (status, reason, iso(datetime.now(timezone.utc))))
        cur.execute('''DELETE FROM notification_delivery WHERE id <=
            COALESCE((SELECT id FROM notification_delivery ORDER BY id DESC LIMIT 1 OFFSET 1000), 0)''')


def list_delivery(providers, args):
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        rows = conn.execute('''SELECT id,status,reason,recorded_at FROM notification_delivery
            WHERE (? IS NULL OR id<?) ORDER BY id DESC LIMIT 21''', (cursor, cursor)).fetchall()
    items = [dict(row) for row in rows[:20]]
    return {'mode': providers.mode, 'items': items,
            'next_cursor': items[-1]['id'] if len(rows) > 20 else None}


def record_test_outcome(test_id, status, reason):
    with db_cursor() as cur:
        cur.execute('''UPDATE notification_tests SET status=?,reason=?,updated_at=?
            WHERE id=? AND status='queued' ''',
            (status, reason, iso(datetime.now(timezone.utc)), test_id))


def request_test(providers, data):
    if (not isinstance(data, dict) or set(data) != {'request_id', 'confirm'}
            or data.get('confirm') is not True or not isinstance(data.get('request_id'), str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', data['request_id'])):
        raise ServiceError('invalid_body', 'Confirm the test and provide a request ID.')
    if providers.mode != 'live' or providers.notification_test is None:
        raise ServiceError('not_available', 'The live Telegram sender is not configured.', 503)
    test_id = data['request_id']
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        existing = conn.execute('SELECT id,status,reason,created_at,updated_at FROM notification_tests WHERE id=?', (test_id,)).fetchone()
        if existing:
            return dict(existing)
        conn.execute('''DELETE FROM notification_tests WHERE status != 'queued' AND id IN
            (SELECT id FROM notification_tests WHERE status != 'queued' ORDER BY created_at DESC LIMIT -1 OFFSET 999)''')
        if conn.execute('SELECT COUNT(*) FROM notification_tests').fetchone()[0] >= 1000:
            raise ServiceError('test_capacity', 'Notification test history is full.', 503)
        conn.execute("INSERT INTO notification_tests (id,status,created_at,updated_at) VALUES (?,'queued',?,?)",
                     (test_id, now, now))
    try:
        accepted = providers.notification_test(test_id)
    except Exception:
        accepted = False
    if not accepted:
        with providers.store.connection(write=True) as conn:
            conn.execute("""UPDATE notification_tests SET status='failed',reason='sender_unavailable',updated_at=?
                WHERE id=? AND status='queued'""", (iso(providers.clock()), test_id))
    return get_test(providers, test_id)


def get_test(providers, test_id):
    rows = providers.store.rows('SELECT id,status,reason,created_at,updated_at FROM notification_tests WHERE id=?', (test_id,))
    if not rows:
        raise ServiceError('not_found', 'Notification test not found.', 404)
    return rows[0]


def recent_tests(providers):
    return {'mode': providers.mode, 'available': providers.mode == 'live' and providers.notification_test is not None,
            'items': providers.store.rows('SELECT id,status,reason,created_at,updated_at FROM notification_tests ORDER BY rowid DESC LIMIT 20')}
