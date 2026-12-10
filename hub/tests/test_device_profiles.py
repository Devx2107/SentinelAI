from test_reviews import AUTH, app


def test_profiles_conflicts_fleet_search_and_validation(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('INSERT INTO devices (node_id,status) VALUES (?,?)', ('node-profile', 'offline'))
    client = app.test_client()
    path = '/api/v1/devices/node-profile/profile'
    assert client.get(path).status_code == 401
    assert client.get(path, headers=AUTH).json['revision'] == 0
    payload = {'display_name': 'Entry sensor', 'location': 'North porch', 'notes': 'Replace battery', 'revision': 0}
    assert client.patch(path, headers=AUTH, json=payload).json['revision'] == 1
    assert client.patch(path, headers=AUTH, json=payload).status_code == 409
    assert client.patch(path, headers=AUTH, json={**payload, 'revision': 1, 'location': 'x' * 81}).status_code == 400
    assert client.patch(path, headers={**AUTH, 'Origin': 'https://example.com'}, json=payload).status_code == 403
    fleet = client.get('/api/v1/fleet-health', headers=AUTH).json
    device = next(item for item in fleet['devices'] if item['node_id'] == 'node-profile')
    assert device['display_name'] == 'Entry sensor' and device['location'] == 'North porch'
    result = client.get('/api/v1/search?q=porch', headers=AUTH).json
    assert any(item['node_id'] == 'node-profile' for item in result['devices'])
    assert client.get('/api/v1/devices/missing/profile', headers=AUTH).status_code == 404
