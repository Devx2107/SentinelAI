import base64
import sqlite3
from datetime import datetime, timezone

import pytest
from dashboard_dev import create_app
from services.common import Store
from services.reviews import list_reviews
from types import SimpleNamespace
from database.db import _SCHEMA

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
AUTH = {'Authorization': 'Basic ' + base64.b64encode(b'admin:dev').decode()}


@pytest.fixture
def app(tmp_path, monkeypatch):
    for key in ('SENTINELAI_DB_PATH', 'SENTINELAI_DASHBOARD_USER', 'SENTINELAI_DASHBOARD_PASSWORD'):
        monkeypatch.delenv(key, raising=False)
    app = create_app(tmp_path / 'demo.db', clock=lambda: NOW)
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        for severity in ('info', 'warning', 'critical'):
            conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         (NOW.isoformat(), 'hub', 'test', 'test', severity, 'activity'))
    return app


def test_review_queue_pagination_and_shared_lifecycle(app):
    client = app.test_client()
    assert client.get('/api/v1/reviews').status_code == 401
    first = client.get('/api/v1/reviews?limit=1', headers=AUTH).json
    assert first['counts'] == {'open': 2, 'resolved': 0}
    assert first['items'][0]['event']['severity'] == 'critical'
    assert first['items'][0]['review'] == {'state': 'open', 'note': '', 'revision': 0, 'updated_at': None}
    second = client.get('/api/v1/reviews?limit=1&cursor=' + str(first['next_cursor']), headers=AUTH).json
    assert second['items'][0]['event']['severity'] == 'warning'
    assert second['next_cursor'] is None
    event_id = first['items'][0]['event']['id']
    saved = client.patch(f'/api/v1/reviews/{event_id}', headers=AUTH,
                         json={'state': 'resolved', 'note': 'Checked camera', 'revision': 0})
    assert saved.status_code == 200 and saved.json['revision'] == 1
    resolved = app.test_client().get('/api/v1/reviews?state=resolved', headers=AUTH).json
    assert resolved['counts'] == {'open': 1, 'resolved': 1}
    assert resolved['items'][0]['review']['note'] == 'Checked camera'
    stale = client.patch(f'/api/v1/reviews/{event_id}', headers=AUTH,
                         json={'state': 'open', 'note': 'stale', 'revision': 0})
    assert stale.status_code == 409
    assert client.get('/api/v1/reviews?state=resolved', headers=AUTH).json['items'][0]['review']['note'] == 'Checked camera'
    reopened = client.patch(f'/api/v1/reviews/{event_id}', headers=AUTH,
                            json={'state': 'open', 'note': '', 'revision': 1})
    assert reopened.status_code == 200 and reopened.json['revision'] == 2


def test_review_validation_and_cross_origin_protection(app):
    client = app.test_client()
    item = client.get('/api/v1/reviews', headers=AUTH).json['items'][0]
    event_id = item['event']['id']
    endpoint = f'/api/v1/reviews/{event_id}'
    data = {'state': 'resolved', 'note': '', 'revision': 0}
    assert client.patch(endpoint, json=data).status_code == 401
    assert client.patch(endpoint, headers={**AUTH, 'Origin': 'https://elsewhere.example'}, json=data).status_code == 403
    for invalid in ({**data, 'note': 'x' * 1001}, {**data, 'revision': True},
                    {**data, 'revision': 2**63}, {**data, 'state': 'ignored'}, {**data, 'extra': 1}):
        assert client.patch(endpoint, headers=AUTH, json=invalid).status_code == 400
    assert client.patch('/api/v1/reviews/999999', headers=AUTH, json=data).status_code == 404
    assert client.get('/api/v1/reviews?state=invalid', headers=AUTH).status_code == 400


def test_schema_upgrade_preserves_events_and_is_idempotent(tmp_path):
    path = tmp_path / 'old.db'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE events (id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, node_id TEXT NOT NULL, sensor TEXT NOT NULL, status TEXT NOT NULL, severity TEXT NOT NULL, confidence REAL, message TEXT NOT NULL)')
        conn.execute("INSERT INTO events VALUES (1, '2026-01-01T00:00:00Z', 'hub', 'test', 'test', 'warning', NULL, 'old event')")
        conn.executescript(_SCHEMA)
        conn.executescript(_SCHEMA)
    result = list_reviews(SimpleNamespace(store=Store(path)), {})
    assert result['items'][0]['event']['message'] == 'old event'
    assert result['items'][0]['review']['revision'] == 0


def test_filters_apply_to_counts_and_pagination_with_half_open_dates(app):
    store = app.extensions['sentinel_providers'].store
    with store.connection(write=True) as conn:
        conn.execute('DELETE FROM events')
        rows = [
            ('2026-12-01T10:00:00Z', 'front & side', 'rfid_auth', 'warning'),
            ('2026-12-01T10:30:00Z', 'front & side', 'rfid_auth', 'warning'),
            ('2026-12-01T10:45:00Z', 'front & side', 'rfid_auth', 'warning'),
            ('2026-12-01T11:00:00Z', 'front & side', 'rfid_auth', 'warning'),
            ('2026-12-01T10:15:00Z', 'back', 'rfid_auth', 'warning'),
            ('2026-12-01T10:15:00Z', 'front & side', 'entry_monitor', 'critical'),
        ]
        for stamp, node, sensor, severity in rows:
            conn.execute('INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
                         (stamp, node, sensor, 'test', severity, 'test'))
        event_id = conn.execute("SELECT id FROM events WHERE node_id = ? AND timestamp = ?", ('front & side', rows[0][0])).fetchone()['id']
    client = app.test_client()
    client.patch(f'/api/v1/reviews/{event_id}', headers=AUTH, json={'state': 'resolved', 'note': '', 'revision': 0})
    args = {'node_id': 'front & side', 'sensor': 'rfid_auth', 'severity': 'warning',
            'since': '2026-12-01T10:00:00Z', 'until': '2026-12-01T11:00:00Z', 'limit': '1'}
    result = client.get('/api/v1/reviews', query_string=args, headers=AUTH).json
    assert result['counts'] == {'open': 2, 'resolved': 1}
    assert result['items'][0]['event']['timestamp'] == rows[2][0]
    assert result['next_cursor'] is not None
    next_page = client.get('/api/v1/reviews', query_string={**args, 'cursor': result['next_cursor']}, headers=AUTH).json
    assert next_page['counts'] == result['counts']
    assert next_page['items'][0]['event']['timestamp'] == rows[1][0]
    assert next_page['next_cursor'] is None
    resolved = client.get('/api/v1/reviews', query_string={**args, 'state': 'resolved'}, headers=AUTH).json
    assert resolved['items'][0]['event']['id'] == event_id
    assert client.get('/api/v1/reviews', query_string={'node_id': "' OR 1=1 --"}, headers=AUTH).json['counts'] == {'open': 0, 'resolved': 0}


@pytest.mark.parametrize('filters', [
    {'severity': 'info'}, {'node_id': 'x' * 129}, {'sensor': 'x' * 129},
    {'since': '2026-12-01T10:00:00'},
    {'since': '2026-12-01T11:00:00Z', 'until': '2026-12-01T11:00:00Z'},
])
def test_filter_validation(app, filters):
    assert app.test_client().get('/api/v1/reviews', query_string=filters, headers=AUTH).status_code == 400
