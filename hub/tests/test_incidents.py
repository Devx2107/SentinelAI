from test_reviews import AUTH, app


def test_incident_lifecycle_and_conflicts(app):
    client = app.test_client()
    assert client.get('/api/v1/incidents').status_code == 401
    events = client.get('/api/v1/reviews', headers=AUTH).json['items']
    ids = [item['event']['id'] for item in events]
    data = {'title': 'Front door', 'state': 'open', 'note': 'Investigating', 'event_ids': ids}
    response = client.post('/api/v1/incidents', headers=AUTH, json=data)
    assert response.status_code == 201
    incident_id = response.json['id']
    case = client.get('/api/v1/incidents', headers=AUTH).json['incidents'][0]
    assert {event['id'] for event in case['events']} == set(ids)
    updated = {**data, 'state': 'closed', 'event_ids': ids[:1], 'revision': case['revision']}
    assert client.patch(f'/api/v1/incidents/{incident_id}', headers=AUTH, json=updated).status_code == 200
    assert client.patch(f'/api/v1/incidents/{incident_id}', headers=AUTH, json=updated).status_code == 409
    case = client.get('/api/v1/incidents', headers=AUTH).json['incidents'][0]
    assert case['state'] == 'closed' and len(case['events']) == 1
    assert client.post('/api/v1/incidents', headers=AUTH, json={**data, 'event_ids': [999999]}).status_code == 400
    assert len(client.get('/api/v1/incidents', headers=AUTH).json['incidents']) == 1
    history = client.get(f'/api/v1/incidents/{incident_id}/history', headers=AUTH).json
    assert [item['revision'] for item in history['items']] == [2, 1]
    assert history['items'][0]['state'] == 'closed'
    assert set(history['items'][1]['event_ids']) == set(ids)
    assert client.get('/api/v1/incidents/999999/history', headers=AUTH).status_code == 404
    assert client.get(f'/api/v1/incidents/{incident_id}/report').status_code == 401
    report_response = client.get(f'/api/v1/incidents/{incident_id}/report', headers=AUTH)
    assert report_response.status_code == 200
    assert 'attachment' in report_response.headers['Content-Disposition']
    report = report_response.json
    assert report['format_version'] == 1
    assert report['incident']['state'] == 'closed'
    assert [event['id'] for event in report['events']] == ids[:1]
    assert [entry['revision'] for entry in report['history']] == [2, 1]
    assert set(report['history'][1]['event_ids']) == set(ids)
    assert client.get('/api/v1/incidents/999999/report', headers=AUTH).status_code == 404


def test_existing_incident_history_starts_with_state_before_first_edit(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        case_id = conn.execute(
            "INSERT INTO incidents (title,state,note,revision,created_at,updated_at) VALUES (?,?,?,?,?,?)",
            ('Existing', 'open', 'Old note', 7, '2026-01-01', '2026-01-02')).lastrowid
    client = app.test_client()
    assert client.get(f'/api/v1/incidents/{case_id}/history', headers=AUTH).json['items'] == []
    payload = {'title': 'Changed', 'state': 'closed', 'note': '', 'event_ids': [], 'revision': 7}
    assert client.patch(f'/api/v1/incidents/{case_id}', headers=AUTH, json=payload).status_code == 200
    history = client.get(f'/api/v1/incidents/{case_id}/history', headers=AUTH).json['items']
    assert [item['revision'] for item in history] == [8, 7]
    assert history[1]['note'] == 'Old note'


def test_incident_search_and_pagination_include_older_cases(app):
    with app.extensions['sentinel_providers'].store.connection(write=True) as conn:
        for index in range(215):
            conn.execute(
                "INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)",
                (f"Case {index}", 'open' if index % 2 == 0 else 'closed', '', '2026-01-01', '2026-01-01'))
    client = app.test_client()
    first = client.get('/api/v1/incidents?state=open&limit=3', headers=AUTH).json
    assert first['total_matching'] == 108
    second = client.get('/api/v1/incidents', headers=AUTH,
                        query_string={'state': 'open', 'limit': 3, 'cursor': first['next_cursor']}).json
    assert {item['id'] for item in first['incidents']}.isdisjoint(item['id'] for item in second['incidents'])
    older = client.get('/api/v1/incidents', headers=AUTH,
                       query_string={'q': 'Case 0', 'state': 'open'}).json
    assert older['total_matching'] == 1 and older['incidents'][0]['title'] == 'Case 0'
    assert client.get('/api/v1/incidents?state=bad', headers=AUTH).status_code == 400
    assert client.get('/api/v1/incidents?cursor=0', headers=AUTH).status_code == 400
