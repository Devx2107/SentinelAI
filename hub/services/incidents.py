"""Operator-managed incident cases and their recorded events."""
from services.common import ServiceError, iso


def list_incidents(providers):
    with providers.store.connection() as conn:
        rows = conn.execute("SELECT * FROM incidents ORDER BY id DESC LIMIT 200").fetchall()
        result = []
        for row in rows:
            case = dict(row)
            case['events'] = [dict(event) for event in conn.execute(
                """SELECT e.* FROM events e JOIN incident_events i ON i.event_id=e.id
                   WHERE i.incident_id=? ORDER BY e.id DESC""", (row['id'],))]
            result.append(case)
    return {'incidents': result}


def save_incident(providers, data, incident_id=None):
    keys = {'title', 'state', 'note', 'event_ids'}
    if incident_id is not None:
        keys.add('revision')
    if (not isinstance(data, dict) or set(data) != keys
            or not isinstance(data.get('title'), str) or not data['title'].strip()
            or len(data['title']) > 120 or data.get('state') not in ('open', 'closed')
            or not isinstance(data.get('note'), str) or len(data['note']) > 4000
            or not isinstance(data.get('event_ids'), list) or len(data['event_ids']) > 100
            or any(type(item) is not int or item < 1 or item > 9223372036854775807 for item in data['event_ids'])
            or len(set(data['event_ids'])) != len(data['event_ids'])
            or (incident_id is not None and (type(data.get('revision')) is not int or data['revision'] < 1))):
        raise ServiceError('invalid_body', 'Provide a title, state, note, and up to 100 distinct event IDs.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        if incident_id is not None:
            existing = conn.execute('SELECT revision FROM incidents WHERE id=?', (incident_id,)).fetchone()
            if existing is None:
                raise ServiceError('not_found', 'Incident not found.', 404)
            if existing['revision'] != data['revision']:
                raise ServiceError('incident_conflict', 'This incident changed elsewhere. Copy your draft and refresh.', 409)
        for event_id in data['event_ids']:
            if conn.execute('SELECT 1 FROM events WHERE id=?', (event_id,)).fetchone() is None:
                raise ServiceError('invalid_body', f'Event {event_id} does not exist.')
        if incident_id is None:
            cursor = conn.execute(
                'INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)',
                (data['title'].strip(), data['state'], data['note'], now, now))
            incident_id = cursor.lastrowid
        else:
            conn.execute('UPDATE incidents SET title=?,state=?,note=?,revision=revision+1,updated_at=? WHERE id=?',
                         (data['title'].strip(), data['state'], data['note'], now, incident_id))
            conn.execute('DELETE FROM incident_events WHERE incident_id=?', (incident_id,))
        conn.executemany('INSERT INTO incident_events (incident_id,event_id) VALUES (?,?)',
                         [(incident_id, event_id) for event_id in data['event_ids']])
    return {'id': incident_id}

