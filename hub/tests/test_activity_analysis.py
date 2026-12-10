from test_reviews import AUTH, app


def test_activity_analysis_boundaries_and_breakdowns(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        conn.executemany(
            'INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
            [('2026-11-30T23:30:00Z', 'door', 'rfid', 'denied', 'warning', 'Denied'),
             ('2026-11-30T22:00:00Z', 'door', 'motion', 'seen', 'info', 'Seen'),
             ('2026-11-01T00:00:00Z', 'old', 'motion', 'seen', 'info', 'Old'),
             ('2026-12-01T00:00:00Z', 'future', 'motion', 'seen', 'critical', 'Future')])
    client = app.test_client()
    assert client.get('/api/v1/activity-analysis').status_code == 401
    result = client.get('/api/v1/activity-analysis?range=24h', headers=AUTH).json
    assert result['total'] == 2
    assert result['devices'] == [{'node_id': 'door', 'count': 2}]
    assert sum(item['count'] for item in result['trend']) == 2
    assert {item['severity']: item['count'] for item in result['severity']} == {'info': 1, 'warning': 1}
    assert client.get('/api/v1/activity-analysis?range=bad', headers=AUTH).status_code == 400
    assert client.get('/api/v1/activity-analysis?range=30d', headers=AUTH).json['total'] == 3
