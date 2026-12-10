from test_reviews import AUTH, app


def test_task_lifecycle_conflicts_and_report(app):
    client = app.test_client()
    case = client.post('/api/v1/incidents', headers=AUTH,
                       json={'title': 'Front door', 'state': 'open', 'note': '', 'event_ids': []}).json
    endpoint = f"/api/v1/incidents/{case['id']}/tasks"
    assert client.get(endpoint).status_code == 401
    assert client.post(endpoint, headers=AUTH, json={'description': ' '}).status_code == 400
    task = client.post(endpoint, headers=AUTH, json={'description': 'Check camera'}).json
    assert task['revision'] == 1 and task['completed'] == 0
    update = {'completed': True, 'revision': 1}
    assert client.patch(f"{endpoint}/{task['id']}", headers=AUTH, json=update).json['completed'] == 1
    assert client.patch(f"{endpoint}/{task['id']}", headers=AUTH, json=update).status_code == 409
    assert client.patch(f"/api/v1/incidents/999/tasks/{task['id']}", headers=AUTH, json=update).status_code == 404
    tasks = client.get(endpoint, headers=AUTH).json['tasks']
    assert tasks[0]['revision'] == 2
    report = client.get(f"/api/v1/incidents/{case['id']}/report", headers=AUTH).json
    assert report['tasks'][0]['description'] == 'Check camera'


def test_queue_filters_counts_and_keyset_pagination(app):
    client = app.test_client()
    assert client.get('/api/v1/tasks').status_code == 401
    case_ids = []
    for state in ('open', 'closed'):
        case_ids.append(client.post('/api/v1/incidents', headers=AUTH,
            json={'title': f'{state} door', 'state': state, 'note': '', 'event_ids': []}).json['id'])
    tasks = []
    for case_id in case_ids:
        for description in ('Check camera', 'Check lock'):
            tasks.append(client.post(f'/api/v1/incidents/{case_id}/tasks', headers=AUTH,
                                     json={'description': description}).json)
    task = tasks[0]
    client.patch(f"/api/v1/incidents/{task['incident_id']}/tasks/{task['id']}", headers=AUTH,
                 json={'completed': True, 'revision': 1})
    first = client.get('/api/v1/tasks', headers=AUTH, query_string={'status': 'all', 'q': 'door', 'limit': 2}).json
    assert first['counts'] == {'open': 3, 'completed': 1}
    second = client.get('/api/v1/tasks', headers=AUTH,
                        query_string={'status': 'all', 'q': 'door', 'limit': 2, 'cursor': first['next_cursor']}).json
    assert len(second['items']) == 2 and second['next_cursor'] is None
    assert {item['id'] for item in first['items']}.isdisjoint(item['id'] for item in second['items'])
    filtered = client.get('/api/v1/tasks', headers=AUTH,
                          query_string={'case_state': 'closed', 'q': 'camera'}).json
    assert filtered['counts'] == {'open': 1, 'completed': 0}
    assert filtered['items'][0]['incident_id'] == case_ids[1]
    assert client.get('/api/v1/tasks?status=invalid', headers=AUTH).status_code == 400


def test_due_dates_conflicts_overdue_and_report(app):
    client = app.test_client()
    incident_id = client.post('/api/v1/incidents', headers=AUTH,
        json={'title': 'Case', 'state': 'open', 'note': '', 'event_ids': []}).json['id']
    endpoint = f'/api/v1/incidents/{incident_id}/tasks'
    task = client.post(endpoint, headers=AUTH, json={'description': 'Check lock'}).json
    url = f"{endpoint}/{task['id']}"
    assert client.patch(url, headers=AUTH, json={'due_at': '2026-11-30T12:00:00Z', 'revision': 1}).status_code == 200
    assert client.patch(url, headers=AUTH, json={'completed': True, 'revision': 1}).status_code == 409
    overdue = client.get('/api/v1/tasks?status=overdue', headers=AUTH).json
    assert [item['id'] for item in overdue['items']] == [task['id']]
    assert client.get(f'/api/v1/incidents/{incident_id}/report', headers=AUTH).json['tasks'][0]['due_at'] == '2026-11-30T12:00:00Z'
    assert client.patch(url, headers=AUTH, json={'due_at': 'invalid', 'revision': 2}).status_code == 400
    assert client.patch(url, headers=AUTH, json={'completed': True, 'revision': 2}).status_code == 200
    assert client.get('/api/v1/tasks?status=overdue', headers=AUTH).json['items'] == []
    assert client.patch(url, headers=AUTH, json={'due_at': None, 'revision': 3}).json['due_at'] is None
