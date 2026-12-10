from dataclasses import replace
import database.db as db
from database.models.device import Device, upsert_device
from test_reviews import AUTH, app


def test_status_history_records_changes_but_not_repeated_heartbeats(app, monkeypatch):
    store = app.extensions['sentinel_providers'].store
    monkeypatch.setattr(db, 'config', replace(db.config, database=replace(db.config.database, path=str(store.path))))
    upsert_device(Device(node_id='hall', status='online', last_seen='2026-11-30T23:00:00Z'))
    upsert_device(Device(node_id='hall', status='online', last_seen='2026-11-30T23:01:00Z'))
    upsert_device(Device(node_id='hall', status='offline', last_seen='2026-11-30T23:02:00Z'))
    client = app.test_client()
    assert client.get('/api/v1/devices/hall/status-history').status_code == 401
    result = client.get('/api/v1/devices/hall/status-history', headers=AUTH).json
    assert [(entry['previous_status'], entry['status']) for entry in result['items']] == [('online', 'offline'), (None, 'online')]
    assert client.get('/api/v1/devices/hall', headers=AUTH).json['last_seen'] == '2026-11-30T23:02:00Z'
    assert client.get('/api/v1/devices/missing/status-history', headers=AUTH).status_code == 404
    assert client.get('/api/v1/devices/hall/status-history?cursor=0', headers=AUTH).status_code == 400


def test_history_paginates_without_duplicate_transitions(app, monkeypatch):
    store = app.extensions['sentinel_providers'].store
    monkeypatch.setattr(db, 'config', replace(db.config, database=replace(db.config.database, path=str(store.path))))
    for index in range(25):
        upsert_device(Device(node_id='hall', status='online' if index % 2 == 0 else 'offline'))
    client = app.test_client()
    first = client.get('/api/v1/devices/hall/status-history', headers=AUTH).json
    second = client.get('/api/v1/devices/hall/status-history', headers=AUTH,
                        query_string={'cursor': first['next_cursor']}).json
    assert len(first['items']) == 20 and len(second['items']) == 5
    assert second['next_cursor'] is None
    assert {entry['id'] for entry in first['items']}.isdisjoint(entry['id'] for entry in second['items'])
