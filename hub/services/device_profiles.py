"""Operator-managed device information."""
from services.common import ServiceError, iso


def get_profile(providers, node_id):
    with providers.store.connection() as conn:
        if conn.execute('SELECT 1 FROM devices WHERE node_id=?', (node_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Device not found.', 404)
        row = conn.execute('SELECT display_name,location,notes,revision,updated_at FROM device_profiles WHERE node_id=?',
                           (node_id,)).fetchone()
    return dict(row) if row else {'display_name': '', 'location': '', 'notes': '', 'revision': 0, 'updated_at': None}


def save_profile(providers, node_id, data):
    if (not isinstance(data, dict) or set(data) != {'display_name', 'location', 'notes', 'revision'}
            or any(not isinstance(data.get(key), str) or len(data[key]) > limit
                   for key, limit in (('display_name', 80), ('location', 80), ('notes', 1000)))
            or type(data.get('revision')) is not int or not 0 <= data['revision'] < 9223372036854775807):
        raise ServiceError('invalid_body', 'Provide a valid name, location, notes and revision.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        if conn.execute('SELECT 1 FROM devices WHERE node_id=?', (node_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Device not found.', 404)
        row = conn.execute('SELECT revision FROM device_profiles WHERE node_id=?', (node_id,)).fetchone()
        revision = row['revision'] if row else 0
        if data['revision'] != revision:
            raise ServiceError('profile_conflict', 'This profile changed elsewhere. Copy your draft and refresh.', 409)
        values = (node_id, data['display_name'].strip(), data['location'].strip(), data['notes'], revision + 1, now)
        conn.execute('''INSERT INTO device_profiles (node_id,display_name,location,notes,revision,updated_at)
            VALUES (?,?,?,?,?,?) ON CONFLICT(node_id) DO UPDATE SET display_name=excluded.display_name,
            location=excluded.location,notes=excluded.notes,revision=excluded.revision,updated_at=excluded.updated_at''', values)
    return {'display_name': values[1], 'location': values[2], 'notes': values[3], 'revision': values[4], 'updated_at': now}
