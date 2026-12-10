from test_reviews import AUTH, app


def test_activity_records_committed_changes_and_ignores_conflicts(app):
    client = app.test_client()
    case_id = client.post('/api/v1/incidents', headers=AUTH,
                          json={'title': 'Door', 'state': 'open', 'note': '', 'event_ids': []}).json['id']
    case = f'/api/v1/incidents/{case_id}'
    client.patch(case + '/triage', headers=AUTH, json={'priority': 'high', 'category': 'Access', 'revision': 0})
    task = client.post(case + '/tasks', headers=AUTH, json={'description': 'Check lock'}).json
    client.patch(case + f"/tasks/{task['id']}", headers=AUTH, json={'completed': True, 'revision': 1})
    assert client.patch(case + f"/tasks/{task['id']}", headers=AUTH,
                        json={'completed': False, 'revision': 1}).status_code == 409
    client.patch(case + f"/tasks/{task['id']}", headers=AUTH,
                 json={'due_at': '2026-12-02T00:00:00Z', 'revision': 2})
    assert client.get(case + '/activity').status_code == 401
    activity = client.get(case + '/activity', headers=AUTH).json
    assert [item['kind'] for item in activity['items']] == [
        'task_due_updated', 'task_status_updated', 'task_created', 'classification_updated', 'case_created']
    assert activity['items'][0]['details']['due_at'] == '2026-12-02T00:00:00Z'
    assert client.get(case + '/report', headers=AUTH).json['activity'] == activity['items']
    assert client.get('/api/v1/incidents/999999/activity', headers=AUTH).status_code == 404
    assert client.get(case + '/activity?cursor=0', headers=AUTH).status_code == 400


def test_activity_pagination(app):
    client = app.test_client()
    case_id = client.post('/api/v1/incidents', headers=AUTH,
                          json={'title': 'Case', 'state': 'open', 'note': '', 'event_ids': []}).json['id']
    endpoint = f'/api/v1/incidents/{case_id}'
    for index in range(25):
        client.post(endpoint + '/tasks', headers=AUTH, json={'description': f'Task {index}'})
    first = client.get(endpoint + '/activity', headers=AUTH).json
    second = client.get(endpoint + '/activity', headers=AUTH, query_string={'cursor': first['next_cursor']}).json
    assert len(first['items']) == 20 and len(second['items']) == 6
    assert second['next_cursor'] is None
    assert {item['id'] for item in first['items']}.isdisjoint(item['id'] for item in second['items'])
