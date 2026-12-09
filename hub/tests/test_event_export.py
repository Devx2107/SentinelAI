import csv
import io

from test_reviews import AUTH, app


def test_filtered_export_has_all_matching_records_and_safe_csv(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.executemany(
            'INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)',
            [('2026-12-01T00:00:00Z', 'porch', 'motion', 'seen', 'warning', '=formula, "quoted"')] * 1005)
    client = app.test_client()
    assert client.get('/api/v1/events/export').status_code == 401
    response = client.get('/api/v1/events/export?node_id=porch', headers=AUTH)
    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.data.decode('utf-8-sig'))))
    assert len(rows) == 1005
    assert all(row['node_id'] == 'porch' for row in rows)
    assert rows[0]['message'] == "'=formula, \"quoted\""
    assert client.get('/api/v1/events/export?since=invalid', headers=AUTH).status_code == 400


def test_disconnected_export_releases_slot(app):
    client = app.test_client()
    response = client.get('/api/v1/events/export', headers=AUTH, buffered=False)
    response.close()
    assert client.get('/api/v1/events/export', headers=AUTH).status_code == 200
