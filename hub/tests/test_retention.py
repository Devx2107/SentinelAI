from test_reviews import AUTH, app


def test_preview_counts_related_records_and_excludes_invalid_dates(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        for timestamp in ('2025-12-31T23:00:00Z', '2026-01-01T00:00:00Z', 'invalid'):
            conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         (timestamp, 'hub', 'motion', 'seen', 'warning', 'Activity'))
        event_id = conn.execute("SELECT id FROM events WHERE timestamp LIKE '2025%'").fetchone()['id']
        conn.execute("INSERT INTO event_reviews (event_id,state,note,updated_at) VALUES (?,?,?,?)",
                     (event_id, 'open', '', '2026-01-01'))
        case_id = conn.execute("INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)",
                               ('Case', 'open', '', '2026-01-01', '2026-01-01')).lastrowid
        conn.execute('INSERT INTO incident_events (incident_id,event_id) VALUES (?,?)', (case_id, event_id))
    client = app.test_client()
    assert client.get('/api/v1/retention/preview').status_code == 401
    assert client.get('/api/v1/retention/preview?before=invalid', headers=AUTH).status_code == 400
    result = client.get('/api/v1/retention/preview', headers=AUTH,
                        query_string={'before': '2026-01-01T00:00:00Z'}).json
    assert result['events'] == 1
    assert result['severity'] == {'info': 0, 'warning': 1, 'critical': 0}
    assert (result['reviews'], result['incident_links'], result['incidents']) == (1, 1, 1)
    assert result['invalid_timestamps'] == 1
    assert result['oldest'] == result['newest'] == '2025-12-31T23:00:00Z'
