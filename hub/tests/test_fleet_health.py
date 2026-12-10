from test_reviews import AUTH, app


def test_fleet_health_uses_current_status_and_windowed_activity(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM devices')
        conn.execute('DELETE FROM events')
        conn.executemany('INSERT INTO devices (node_id,status,last_seen) VALUES (?,?,?)',
                         [('front', 'online', '2026-11-30T23:59:30Z'),
                          ('back', 'online', '2026-11-30T20:00:00Z'),
                          ('garage', 'offline', '2026-11-30T23:59:00Z')])
        conn.executemany('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         [('2026-11-30T23:00:00Z', 'front', 'motion', 'seen', 'warning', 'Activity'),
                          ('2026-11-29T23:59:00Z', 'front', 'motion', 'seen', 'critical', 'Old')])
        conn.execute('INSERT INTO device_status_history (node_id,previous_status,status,recorded_at) VALUES (?,?,?,?)',
                     ('garage', 'online', 'offline', '2026-11-30T23:59:00Z'))
    client = app.test_client()
    assert client.get('/api/v1/fleet-health').status_code == 401
    result = client.get('/api/v1/fleet-health', headers=AUTH).json
    assert result['counts'] == {'online': 1, 'stale': 1, 'offline': 1}
    front = next(item for item in result['devices'] if item['node_id'] == 'front')
    assert (front['events_24h'], front['attention_24h']) == (1, 1)
    assert result['transitions'][0]['node_id'] == 'garage'
