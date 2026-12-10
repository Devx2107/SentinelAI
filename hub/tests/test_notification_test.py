import asyncio
from dataclasses import replace
import database.db as db
from modules.telegram_alerts.sender import TelegramSender
from services.notification_delivery import record_test_outcome
from test_reviews import AUTH, app


def test_test_request_is_idempotent_and_reports_outcome(app, monkeypatch):
    providers = app.extensions['sentinel_providers']
    monkeypatch.setattr(db, 'config', replace(db.config, database=replace(db.config.database, path=str(providers.store.path))))
    client = app.test_client()
    body = {'confirm': True, 'request_id': 'test_request_123456'}
    assert client.post('/api/v1/notifications/tests', json=body).status_code == 401
    assert client.post('/api/v1/notifications/tests', headers=AUTH, json=body).status_code == 503
    providers.mode = 'live'
    calls = []
    providers.notification_test = lambda test_id: calls.append(test_id) or True
    first = client.post('/api/v1/notifications/tests', headers=AUTH, json=body).json
    second = client.post('/api/v1/notifications/tests', headers=AUTH, json=body).json
    assert first['status'] == second['status'] == 'queued' and calls == [body['request_id']]
    record_test_outcome(body['request_id'], 'delivered', 'accepted')
    assert client.get('/api/v1/notifications/tests/' + body['request_id'], headers=AUTH).json['status'] == 'delivered'
    assert client.get('/api/v1/notifications/tests', headers=AUTH).json['items'][0]['reason'] == 'accepted'
    assert client.post('/api/v1/notifications/tests', headers={**AUTH, 'Origin': 'https://example.com'}, json=body).status_code == 403


def test_test_sender_reports_acceptance_and_queue_drops():
    results = []
    sender = TelegramSender('token', 'chat', queue_size=1, retry_delays=(),
                            record_test_outcome=lambda *args: results.append(args))
    assert sender.submit('first', test_id='test_one')
    assert sender.submit('second', test_id='test_two')
    assert results == [('test_one', 'dropped', 'queue_full')]
    class Bot:
        async def send_message(self, **kwargs):
            pass
    assert asyncio.run(sender._deliver(Bot(), 'second', 'test_two'))
    assert results[-1] == ('test_two', 'delivered', 'accepted')


def test_unavailable_sender_records_failed_result(app):
    providers = app.extensions['sentinel_providers']
    providers.mode = 'live'
    providers.notification_test = lambda _test_id: False
    response = app.test_client().post('/api/v1/notifications/tests', headers=AUTH,
        json={'confirm': True, 'request_id': 'test_request_654321'})
    assert response.json['status'] == 'failed' and response.json['reason'] == 'sender_unavailable'
