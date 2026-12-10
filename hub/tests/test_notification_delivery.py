import asyncio
from dataclasses import replace

import database.db as db
from modules.telegram_alerts.sender import TelegramSender
from services.notification_delivery import record_delivery
from test_reviews import AUTH, app


class Rejected(Exception):
    pass


class Bot:
    def __init__(self, error=None):
        self.error = error

    async def send_message(self, **kwargs):
        if self.error:
            raise self.error


def test_delivery_outcomes_are_recorded_without_message_or_credentials(app, monkeypatch):
    store = app.extensions['sentinel_providers'].store
    monkeypatch.setattr(db, 'config', replace(db.config, database=replace(db.config.database, path=str(store.path))))
    sender = TelegramSender('secret-token', 'secret-chat', retry_delays=(), record_outcome=record_delivery)
    assert asyncio.run(sender._deliver(Bot(), 'private message')) is True
    assert asyncio.run(sender._deliver(Bot(Rejected('secret-token')), 'private message')) is False
    client = app.test_client()
    assert client.get('/api/v1/notifications/delivery').status_code == 401
    result = client.get('/api/v1/notifications/delivery', headers=AUTH).json
    assert [(entry['status'], entry['reason']) for entry in result['items']] == [('failed', 'rejected'), ('delivered', 'accepted')]
    assert 'secret' not in str(result) and 'private' not in str(result)
    assert client.get('/api/v1/notifications/delivery?cursor=0', headers=AUTH).status_code == 400


def test_queue_overflow_and_failed_recorder_do_not_block_sender():
    outcomes = []
    sender = TelegramSender('token', 'chat', queue_size=1, record_outcome=lambda status, reason: outcomes.append((status, reason)))
    assert sender.submit('one') and sender.submit('two')
    assert outcomes == [('dropped', 'queue_full')]
    broken = TelegramSender('token', 'chat', retry_delays=(), record_outcome=lambda *_: (_ for _ in ()).throw(RuntimeError('sensitive')))
    assert asyncio.run(broken._deliver(Bot(), 'message')) is True


def test_delivery_history_is_bounded(app, monkeypatch):
    store = app.extensions['sentinel_providers'].store
    monkeypatch.setattr(db, 'config', replace(db.config, database=replace(db.config.database, path=str(store.path))))
    with store.connection(write=True) as conn:
        conn.executemany('INSERT INTO notification_delivery (status,reason,recorded_at) VALUES (?,?,?)',
                         [('delivered', 'accepted', '2026-01-01')] * 1000)
    record_delivery('failed', 'rejected')
    with store.connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM notification_delivery').fetchone()[0] == 1000
    client = app.test_client()
    first = client.get('/api/v1/notifications/delivery', headers=AUTH).json
    second = client.get('/api/v1/notifications/delivery', headers=AUTH,
                        query_string={'cursor': first['next_cursor']}).json
    assert len(first['items']) == len(second['items']) == 20
    assert {item['id'] for item in first['items']}.isdisjoint(item['id'] for item in second['items'])
