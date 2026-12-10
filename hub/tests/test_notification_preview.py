from test_reviews import AUTH, app


def test_preview_replays_cooldown_and_masks_card_identifiers(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        for timestamp in ('2026-11-30T23:58:00Z', '2026-11-30T23:58:30Z', '2026-11-30T23:59:30Z'):
            conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         (timestamp, 'front', 'rfid_auth', 'card_denied', 'warning', 'RFID card ABCDEF123456 denied'))
    client = app.test_client()
    assert client.get('/api/v1/notifications/preview').status_code == 401
    result = client.get('/api/v1/notifications/preview?cooldown=60&rate=20', headers=AUTH).json
    assert len(result['items']) == 3
    assert result['items'][0]['alert'] is not None
    assert result['items'][1]['alert'] is None
    assert 'suppressed' in result['items'][2]['alert']
    assert 'ABCDEF123456' not in str(result)
    assert client.get('/api/v1/notifications/preview?severity=bad', headers=AUTH).status_code == 400
    assert client.get('/api/v1/notifications/preview?rate=0', headers=AUTH).status_code == 400
