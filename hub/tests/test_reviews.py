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
