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


def test_purge_requires_current_preview_and_cascades_related_records(app):
    client = app.test_client()
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        older = conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
            ('2025-12-01T00:00:00Z', 'hub', 'motion', 'seen', 'warning', 'Old')).lastrowid
        newer = conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
            ('2026-02-01T00:00:00Z', 'hub', 'motion', 'seen', 'info', 'New')).lastrowid
        case_id = conn.execute('INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)',
                               ('Case', 'open', 'Notes survive', '2026-01-01', '2026-01-01')).lastrowid
        conn.execute('INSERT INTO incident_events (incident_id,event_id) VALUES (?,?)', (case_id, older))
        conn.execute('INSERT INTO event_reviews (event_id,state,note,updated_at) VALUES (?,?,?,?)',
                     (older, 'open', 'Review', '2026-01-01'))
    cutoff = '2026-01-01T00:00:00Z'
    preview = client.get('/api/v1/retention/preview', headers=AUTH, query_string={'before': cutoff}).json
    payload = {'before': cutoff, 'fingerprint': preview['fingerprint'], 'confirmation': 'DELETE'}
    assert client.post('/api/v1/retention/purge', json=payload).status_code == 401
    assert client.post('/api/v1/retention/purge', headers={**AUTH, 'Origin': 'https://example.com'}, json=payload).status_code == 403
    assert client.post('/api/v1/retention/purge', headers=AUTH, json={**payload, 'confirmation': 'yes'}).status_code == 400
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute("UPDATE event_reviews SET note='Changed' WHERE event_id=?", (older,))
    assert client.post('/api/v1/retention/purge', headers=AUTH, json=payload).status_code == 409
    with app.extensions['sentinel_providers'].store.connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM events').fetchone()[0] == 2
    fresh = client.get('/api/v1/retention/preview', headers=AUTH, query_string={'before': cutoff}).json
    response = client.post('/api/v1/retention/purge', headers=AUTH, json={**payload, 'fingerprint': fresh['fingerprint']})
    assert response.json['deleted_events'] == 1
    with app.extensions['sentinel_providers'].store.connection() as conn:
        assert [row['id'] for row in conn.execute('SELECT id FROM events')] == [newer]
        assert conn.execute('SELECT COUNT(*) FROM event_reviews').fetchone()[0] == 0
        assert conn.execute('SELECT COUNT(*) FROM incident_events').fetchone()[0] == 0
        assert conn.execute('SELECT note FROM incidents WHERE id=?', (case_id,)).fetchone()['note'] == 'Notes survive'
