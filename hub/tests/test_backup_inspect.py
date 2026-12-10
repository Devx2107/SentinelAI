import io
import sqlite3

from test_reviews import AUTH, app


def test_inspect_valid_backup_and_reject_invalid_uploads(app, tmp_path):
    client = app.test_client()
    snapshot = app.extensions['sentinel_providers'].store.path.read_bytes()
    assert client.post('/api/v1/backup/inspect', data={'file': (io.BytesIO(snapshot), 'backup.db')}).status_code == 401
    result = client.post('/api/v1/backup/inspect', headers=AUTH,
                         data={'file': (io.BytesIO(snapshot), 'backup.db')}).json
    assert result['integrity'] == 'ok' and result['compatible'] is True
    assert result['counts']['events'] == 3
    assert result['size_bytes'] == len(snapshot)
    assert client.post('/api/v1/backup/inspect', headers=AUTH,
                       data={'file': (io.BytesIO(b'not sqlite'), 'bad.db')}).status_code == 422
    assert client.post('/api/v1/backup/inspect', headers=AUTH, json={}).status_code == 415
    assert client.post('/api/v1/backup/inspect', headers={**AUTH, 'Origin': 'https://example.com'},
                       data={'file': (io.BytesIO(snapshot), 'backup.db')}).status_code == 403


def test_inspect_incompatible_sqlite_without_exposing_paths(app, tmp_path):
    path = tmp_path / 'other.db'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE unrelated (id INTEGER)')
    response = app.test_client().post('/api/v1/backup/inspect', headers=AUTH,
                                      data={'file': (io.BytesIO(path.read_bytes()), 'other.db')})
    assert response.status_code == 200
    result = response.json
    assert result['compatible'] is False
    assert set(result['missing_or_incompatible']) == {'events', 'devices', 'known_cards'}
    assert str(tmp_path) not in str(result)


def test_inspection_rejects_oversized_upload(app):
    response = app.test_client().post('/api/v1/backup/inspect', headers=AUTH,
        data={'file': (io.BytesIO(b'x' * (20 * 1024 * 1024)), 'large.db')})
    assert response.status_code == 413
