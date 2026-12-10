"""Shared device groups with optimistic concurrency."""
from services.common import ServiceError, iso
from services.devices import shape_device


def list_groups(providers):
    now = providers.clock()
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        groups = []
        for row in conn.execute('SELECT * FROM device_groups ORDER BY id DESC').fetchall():
            group = dict(row)
            group['archived'] = bool(group['archived'])
            rows = conn.execute('''SELECT d.*,COALESCE(p.display_name,'') AS display_name,
                COALESCE(p.location,'') AS location FROM device_group_members m
                JOIN devices d ON d.node_id=m.node_id LEFT JOIN device_profiles p ON p.node_id=d.node_id
                WHERE m.group_id=? ORDER BY d.node_id''', (row['id'],)).fetchall()
            group['devices'] = [shape_device(device, now, providers.stale_after_seconds) for device in rows]
            groups.append(group)
    return {'generated_at': iso(now), 'groups': groups}


def save_group(providers, data, group_id=None):
    required = {'name', 'description', 'archived', 'node_ids'}
    if group_id is not None:
        required.add('revision')
    if (not isinstance(data, dict) or set(data) != required
            or not isinstance(data.get('name'), str) or not data['name'].strip() or len(data['name']) > 80
            or not isinstance(data.get('description'), str) or len(data['description']) > 500
            or type(data.get('archived')) is not bool or not isinstance(data.get('node_ids'), list)
            or len(data['node_ids']) > 100
            or any(not isinstance(node, str) or not node for node in data['node_ids'])
            or len(set(data['node_ids'])) != len(data['node_ids'])
            or (group_id is not None and (type(data.get('revision')) is not int
                or not 1 <= data['revision'] < 9223372036854775807))):
        raise ServiceError('invalid_body', 'Provide a valid group name, description, state and up to 100 distinct devices.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        if group_id is not None:
            row = conn.execute('SELECT revision FROM device_groups WHERE id=?', (group_id,)).fetchone()
            if row is None:
                raise ServiceError('not_found', 'Device group not found.', 404)
            if row['revision'] != data['revision']:
                raise ServiceError('group_conflict', 'This group changed elsewhere. Copy your changes and refresh.', 409)
        for node in data['node_ids']:
            if conn.execute('SELECT 1 FROM devices WHERE node_id=?', (node,)).fetchone() is None:
                raise ServiceError('invalid_body', 'A selected device no longer exists. Refresh and try again.')
        if group_id is None:
            if conn.execute('SELECT COUNT(*) FROM device_groups').fetchone()[0] >= 50:
                raise ServiceError('group_limit', 'The hub has reached its limit of 50 groups.', 409)
            group_id = conn.execute('INSERT INTO device_groups (name,description,archived,updated_at) VALUES (?,?,?,?)',
                                    (data['name'].strip(), data['description'], int(data['archived']), now)).lastrowid
        else:
            conn.execute('''UPDATE device_groups SET name=?,description=?,archived=?,revision=revision+1,updated_at=?
                WHERE id=?''', (data['name'].strip(), data['description'], int(data['archived']), now, group_id))
            conn.execute('DELETE FROM device_group_members WHERE group_id=?', (group_id,))
        conn.executemany('INSERT INTO device_group_members (group_id,node_id) VALUES (?,?)',
                         [(group_id, node) for node in data['node_ids']])
    return {'id': group_id}
