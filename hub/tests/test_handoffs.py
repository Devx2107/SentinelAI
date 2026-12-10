from test_reviews import AUTH, app

URL = '/api/v1/handoffs'
BRIEF = {'request_id': 'a' * 32, 'period': '7d', 'title': 'Evening shift',
         'author': 'Sam', 'notes': 'Check the open reviews first.'}


def test_handoff_keeps_snapshot_and_handles_retries(app):
    client = app.test_client()
    assert client.get(URL).status_code == 401
    assert client.post(URL, json=BRIEF, headers={**AUTH, 'Sec-Fetch-Site': 'cross-site'}).status_code == 403
    response = client.post(URL, json=BRIEF, headers=AUTH)
    assert response.status_code == 201
    saved = response.json
    assert saved['snapshot'] == client.get('/api/v1/operations-digest?range=7d', headers=AUTH).json
    assert saved['snapshot']['open_reviews'] == 2
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
    assert client.get('/api/v1/operations-digest', headers=AUTH).json['open_reviews'] == 0
    path = f"{URL}/{saved['id']}"
    assert app.test_client().get(path, headers=AUTH).json == saved
    repeat = client.post(URL, json=BRIEF, headers=AUTH)
    assert repeat.status_code == 200 and repeat.json == saved
    assert client.post(URL, json={**BRIEF, 'notes': 'Changed'}, headers=AUTH).status_code == 409
    assert len(client.get(URL + '?state=pending', headers=AUTH).json['items']) == 1

    receipt = client.post(path + '/acknowledge', headers=AUTH, json={'reader': 'Lee'}).json
    assert receipt['acknowledged_by'] == 'Lee' and receipt['acknowledged_at']
    assert receipt['snapshot'] == saved['snapshot']
    assert client.post(path + '/acknowledge', headers=AUTH, json={'reader': 'Lee'}).json == receipt
    assert client.post(path + '/acknowledge', headers=AUTH, json={'reader': 'Jo'}).status_code == 409
    assert client.get(URL + '?state=pending', headers=AUTH).json['items'] == []
    assert client.get(URL + '?state=acknowledged', headers=AUTH).json['items'][0]['acknowledged_by'] == 'Lee'


def test_archive_pages_and_invalid_inputs(app):
    client = app.test_client()
    ids = [client.post(URL, headers=AUTH, json={**BRIEF, 'request_id': ch * 32}).json['id'] for ch in 'abc']
    first = client.get(URL + '?limit=2', headers=AUTH).json
    assert [row['id'] for row in first['items']] == [ids[2], ids[1]]
    assert 'snapshot' not in first['items'][0]
    second = client.get(f"{URL}?limit=2&cursor={first['next_cursor']}", headers=AUTH).json
    assert [row['id'] for row in second['items']] == ids[:1] and second['next_cursor'] is None
    for bad in ([], {**BRIEF, 'period': '1h'}, {**BRIEF, 'request_id': 'bad'}, {**BRIEF, 'notes': ' '}):
        assert client.post(URL, headers=AUTH, json=bad).status_code == 400
    for query in ('?state=bad', '?cursor=-1', '?limit=0'):
        assert client.get(URL + query, headers=AUTH).status_code == 400
    assert client.get(URL + '/999', headers=AUTH).status_code == 404
    assert client.post(URL + '/999/acknowledge', headers=AUTH, json={'reader': 'Sam'}).status_code == 404
