from test_reviews import AUTH, app


def test_watchlist_counts_filters_conflicts_and_archive(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        for timestamp, node, severity in [('2026-11-30T12:00:00Z', 'front', 'warning'),
                                           ('2026-11-29T12:00:00Z', 'front', 'warning'),
                                           ('2026-11-30T12:00:00Z', 'back', 'warning')]:
            conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         (timestamp, node, 'motion', 'seen', severity, 'Door activity'))
    client = app.test_client()
    payload = {'name': 'Front alerts', 'filters': {'node_id': 'front', 'sensor': 'motion', 'severity': 'warning', 'status': '', 'q': 'Door'},
               'period': '24h', 'enabled': True}
    assert client.get('/api/v1/watchlists').status_code == 401
    watchlist_id = client.post('/api/v1/watchlists', headers=AUTH, json=payload).json['id']
    item = client.get('/api/v1/watchlists', headers=AUTH).json['items'][0]
    assert item['count'] == 1 and item['enabled'] is True and item['revision'] == 1
    update = {**payload, 'enabled': False, 'period': '7d', 'revision': 1}
    assert client.patch(f'/api/v1/watchlists/{watchlist_id}', headers=AUTH, json=update).status_code == 200
    assert client.patch(f'/api/v1/watchlists/{watchlist_id}', headers=AUTH, json=update).status_code == 409
    item = client.get('/api/v1/watchlists', headers=AUTH).json['items'][0]
    assert item['count'] == 2 and item['enabled'] is False
    assert client.post('/api/v1/watchlists', headers=AUTH, json={**payload, 'period': 'bad'}).status_code == 400
    assert client.post('/api/v1/watchlists', headers={**AUTH, 'Origin': 'https://example.com'}, json=payload).status_code == 403
