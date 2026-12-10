from test_reviews import AUTH, app


def test_playbook_application_is_atomic_and_idempotent(app):
    client = app.test_client()
    book = {'name': 'Door', 'description': 'Review access', 'steps': ['Check camera', 'Inspect lock'], 'archived': False}
    assert client.get('/api/v1/playbooks').status_code == 401
    book_id = client.post('/api/v1/playbooks', headers=AUTH, json=book).json['id']
    case_id = client.post('/api/v1/incidents', headers=AUTH,
                          json={'title': 'Door', 'state': 'open', 'note': '', 'event_ids': []}).json['id']
    endpoint = f'/api/v1/incidents/{case_id}/playbook-applications'
    payload = {'playbook_id': book_id, 'revision': 1, 'request_id': 'request_1234567890'}
    result = client.post(endpoint, headers=AUTH, json=payload).json
    assert len(result['task_ids']) == 2 and result['replayed'] is False
    again = client.post(endpoint, headers=AUTH, json=payload).json
    assert again['task_ids'] == result['task_ids'] and again['replayed'] is True
    assert len(client.get(f'/api/v1/incidents/{case_id}/tasks', headers=AUTH).json['tasks']) == 2
    activities = client.get(f'/api/v1/incidents/{case_id}/activity', headers=AUTH).json['items']
    assert sum(item['kind'] == 'playbook_applied' for item in activities) == 1
    assert client.patch(f'/api/v1/playbooks/{book_id}', headers=AUTH,
                        json={**book, 'revision': 1, 'archived': True}).status_code == 200
    assert client.post(endpoint, headers=AUTH, json=payload).json['replayed'] is True
    assert client.post('/api/v1/incidents/999999/playbook-applications', headers=AUTH, json=payload).status_code == 409
    assert client.patch(f'/api/v1/playbooks/{book_id}', headers=AUTH,
                        json={**book, 'revision': 1}).status_code == 409
    assert client.post(endpoint, headers=AUTH, json={**payload, 'request_id': 'request_9876543210'}).status_code == 409
    assert client.post(endpoint, headers={**AUTH, 'Origin': 'https://example.com'}, json=payload).status_code == 403


def test_application_rejects_task_limit_without_partial_changes(app):
    client = app.test_client()
    book_id = client.post('/api/v1/playbooks', headers=AUTH,
        json={'name': 'Two steps', 'description': '', 'steps': ['One', 'Two'], 'archived': False}).json['id']
    case_id = client.post('/api/v1/incidents', headers=AUTH,
        json={'title': 'Case', 'state': 'open', 'note': '', 'event_ids': []}).json['id']
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        conn.executemany('INSERT INTO incident_tasks (incident_id,description,created_at,updated_at) VALUES (?,?,?,?)',
                         [(case_id, 'Existing', '2026-01-01', '2026-01-01')] * 99)
    response = client.post(f'/api/v1/incidents/{case_id}/playbook-applications', headers=AUTH,
                           json={'playbook_id': book_id, 'revision': 1, 'request_id': 'request_1234567890'})
    assert response.status_code == 409
    assert len(client.get(f'/api/v1/incidents/{case_id}/tasks', headers=AUTH).json['tasks']) == 99
