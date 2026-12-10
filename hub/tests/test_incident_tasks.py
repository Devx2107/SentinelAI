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
