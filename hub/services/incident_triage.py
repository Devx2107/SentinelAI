"""Shared case classification with optimistic concurrency."""
from services.common import ServiceError, iso
from services.incident_activity import record_activity

PRIORITIES = ('unassigned', 'low', 'medium', 'high', 'critical')


def get_triage(providers, incident_id):
    with providers.store.connection() as conn:
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        row = conn.execute('SELECT priority,category,revision,updated_at FROM incident_triage WHERE incident_id=?',
                           (incident_id,)).fetchone()
    return dict(row) if row else {'priority': 'unassigned', 'category': '', 'revision': 0, 'updated_at': None}


def save_triage(providers, incident_id, data):
    if (not isinstance(data, dict) or set(data) != {'priority', 'category', 'revision'}
            or data.get('priority') not in PRIORITIES
            or not isinstance(data.get('category'), str) or len(data['category']) > 64
            or type(data.get('revision')) is not int or not 0 <= data['revision'] < 9223372036854775807):
        raise ServiceError('invalid_body', 'Provide a valid priority, category up to 64 characters and revision.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        row = conn.execute('SELECT revision FROM incident_triage WHERE incident_id=?', (incident_id,)).fetchone()
        revision = row['revision'] if row else 0
        if revision != data['revision']:
            raise ServiceError('triage_conflict', 'Classification changed elsewhere. Copy your changes and refresh.', 409)
        conn.execute('''INSERT INTO incident_triage (incident_id,priority,category,revision,updated_at)
            VALUES (?,?,?,?,?) ON CONFLICT(incident_id) DO UPDATE SET priority=excluded.priority,
            category=excluded.category,revision=excluded.revision,updated_at=excluded.updated_at''',
            (incident_id, data['priority'], data['category'].strip(), revision + 1, now))
        record_activity(conn, incident_id, 'classification_updated',
                        {'priority': data['priority'], 'category': data['category'].strip()}, now)
    return {'priority': data['priority'], 'category': data['category'].strip(), 'revision': revision + 1, 'updated_at': now}
