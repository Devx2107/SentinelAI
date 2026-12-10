"""Bounded notification outcomes without message or credential storage."""
from datetime import datetime, timezone
from database.db import db_cursor
from services.common import integer, iso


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
