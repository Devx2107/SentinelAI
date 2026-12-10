from test_reviews import AUTH, app


def test_search_across_sources_and_case_detail(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute("INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)",
                     ('2026-11-30T00:00:00Z', 'porch', 'motion', 'seen', 'warning', 'Porch movement'))
        incident_id = conn.execute("INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)",
                                   ('Investigation', 'open', 'Check porch', '2026-01-01', '2026-01-01')).lastrowid
        conn.execute("INSERT INTO devices (node_id,status) VALUES (?,?)", ('porch-node', 'offline'))
    client = app.test_client()
    assert client.get('/api/v1/search?q=porch').status_code == 401
    result = client.get('/api/v1/search?q=PORCH', headers=AUTH).json
    assert len(result['events']) == len(result['incidents']) == len(result['devices']) == 1
    assert 'note' not in result['incidents'][0]
    assert client.get(f'/api/v1/incidents/{incident_id}', headers=AUTH).json['title'] == 'Investigation'
    assert client.get('/api/v1/incidents/999999', headers=AUTH).status_code == 404
    assert client.get('/api/v1/search?q=%25', headers=AUTH).json['events'] == []
    assert client.get('/api/v1/search?q=', headers=AUTH).status_code == 400
