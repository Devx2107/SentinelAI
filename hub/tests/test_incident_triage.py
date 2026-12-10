from test_reviews import AUTH, app


def test_triage_defaults_filters_conflict_and_report(app):
    client = app.test_client()
    case_id = client.post('/api/v1/incidents', headers=AUTH,
                          json={'title': 'Door', 'state': 'open', 'note': '', 'event_ids': []}).json['id']
    endpoint = f'/api/v1/incidents/{case_id}/triage'
    assert client.get(endpoint).status_code == 401
    assert client.get(endpoint, headers=AUTH).json['priority'] == 'unassigned'
    assert client.get('/api/v1/incidents?priority=unassigned', headers=AUTH).json['total_matching'] == 1
    payload = {'priority': 'high', 'category': 'Access', 'revision': 0}
    assert client.patch(endpoint, headers=AUTH, json=payload).json['revision'] == 1
    assert client.patch(endpoint, headers=AUTH, json=payload).status_code == 409
    assert client.get('/api/v1/incidents?priority=high&category=acce', headers=AUTH).json['total_matching'] == 1
    assert client.get('/api/v1/incidents?priority=low', headers=AUTH).json['total_matching'] == 0
    assert client.get(f'/api/v1/incidents/{case_id}/report', headers=AUTH).json['triage']['category'] == 'Access'
    assert client.patch(endpoint, headers=AUTH, json={'priority': 'bad', 'category': '', 'revision': 1}).status_code == 400
    assert client.get('/api/v1/incidents/999999/triage', headers=AUTH).status_code == 404
