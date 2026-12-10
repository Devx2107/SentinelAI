from test_reviews import AUTH, app


def test_group_lifecycle_membership_status_and_conflicts(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM devices')
        conn.executemany('INSERT INTO devices (node_id,status,last_seen) VALUES (?,?,?)',
                         [('front', 'online', '2026-11-30T23:59:30Z'),
                          ('back', 'offline', '2026-11-30T23:59:00Z')])
    client = app.test_client()
    payload = {'name': 'Entrance', 'description': 'Doors', 'archived': False, 'node_ids': ['front', 'back']}
    assert client.get('/api/v1/device-groups').status_code == 401
    group_id = client.post('/api/v1/device-groups', headers=AUTH, json=payload).json['id']
    group = client.get('/api/v1/device-groups', headers=AUTH).json['groups'][0]
    assert {device['node_id']: device['effective_status'] for device in group['devices']} == {'front': 'online', 'back': 'offline'}
    update = {**payload, 'node_ids': ['front'], 'archived': True, 'revision': 1}
    assert client.patch(f'/api/v1/device-groups/{group_id}', headers=AUTH, json=update).status_code == 200
    assert client.patch(f'/api/v1/device-groups/{group_id}', headers=AUTH, json=update).status_code == 409
    bad = {**payload, 'node_ids': ['missing'], 'revision': 2}
    assert client.patch(f'/api/v1/device-groups/{group_id}', headers=AUTH, json=bad).status_code == 400
    group = client.get('/api/v1/device-groups', headers=AUTH).json['groups'][0]
    assert group['archived'] is True and [device['node_id'] for device in group['devices']] == ['front']
    assert client.post('/api/v1/device-groups', headers={**AUTH, 'Origin': 'https://example.com'}, json=payload).status_code == 403
