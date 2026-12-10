from test_reviews import AUTH, app


def test_digest_distinguishes_activity_period_and_current_backlogs(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        for timestamp, severity in [('2026-11-30T00:00:00Z', 'warning'),
                                    ('2026-11-29T23:59:00Z', 'critical'),
                                    ('2026-12-01T00:00:00Z', 'info')]:
            conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         (timestamp, 'front', 'motion', 'seen', severity, 'Activity'))
        case_id = conn.execute('INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)',
                               ('Case', 'open', '', '2026-01-01', '2026-11-30T10:00:00Z')).lastrowid
        task_id = conn.execute('INSERT INTO incident_tasks (incident_id,description,created_at,updated_at) VALUES (?,?,?,?)',
                               (case_id, 'Review', '2026-01-01', '2026-01-01')).lastrowid
        conn.execute('INSERT INTO incident_task_schedule (task_id,due_at) VALUES (?,?)',
                     (task_id, '2026-11-30T23:59:00Z'))
    client = app.test_client()
    assert client.get('/api/v1/operations-digest').status_code == 401
    result = client.get('/api/v1/operations-digest?range=24h', headers=AUTH).json
    assert result['events'] == {'total': 1, 'warning': 1, 'critical': 0}
    assert result['open_reviews'] == 2
    assert result['cases'] == {'open': 1, 'closed': 0}
    assert result['tasks'] == {'open': 1, 'overdue': 1}
    assert result['recent_cases'][0]['id'] == case_id
    assert client.get('/api/v1/operations-digest?range=bad', headers=AUTH).status_code == 400
