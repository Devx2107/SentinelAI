"""Transactional incident change records."""
import json
from services.common import ServiceError, integer


def record_activity(conn, incident_id, kind, details, timestamp):
    conn.execute('INSERT INTO incident_activity (incident_id,kind,details,created_at) VALUES (?,?,?,?)',
                 (incident_id, kind, json.dumps(details), timestamp))


def list_activity(providers, incident_id, args):
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        rows = conn.execute('''SELECT id,kind,details,created_at FROM incident_activity
            WHERE incident_id=? AND (? IS NULL OR id<?) ORDER BY id DESC LIMIT 21''',
            (incident_id, cursor, cursor)).fetchall()
    items = [dict(row) for row in rows[:20]]
    for item in items:
        item['details'] = json.loads(item['details'])
    return {'items': items, 'next_cursor': items[-1]['id'] if len(rows) > 20 else None}
