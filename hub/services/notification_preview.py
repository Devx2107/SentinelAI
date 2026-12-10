"""Replay recent events through an isolated notification policy."""
from datetime import datetime, timedelta, timezone

from database.models.event import Event
from services.common import ServiceError, integer, iso


def notification_preview(providers, args):
    from modules.telegram_alerts.policy import AlertPolicy, VALID_SEVERITIES

    severity = args.get('severity', 'warning')
    if severity not in VALID_SEVERITIES:
        raise ServiceError('invalid_parameter', 'severity must be info, warning or critical.')
    cooldown = integer(args.get('cooldown', 60), 'cooldown', minimum=0, maximum=86400)
    rate = integer(args.get('rate', 20), 'rate', maximum=120)
    end = providers.clock()
    start = end - timedelta(hours=24)
    with providers.store.connection() as conn:
        rows = conn.execute('''SELECT * FROM events
            WHERE julianday(timestamp) >= julianday(?) AND julianday(timestamp) < julianday(?)
            ORDER BY julianday(timestamp) DESC, id DESC LIMIT 101''', (iso(start), iso(end))).fetchall()
    truncated = len(rows) > 100
    rows = list(reversed(rows[:100]))
    clock = [0.0]
    policy = AlertPolicy(severity, cooldown, rate, clock=lambda: clock[0])
    results = []
    for row in rows:
        event = Event(**dict(row))
        stamp = datetime.fromisoformat(event.timestamp.replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        clock[0] = stamp.timestamp()
        message = policy.evaluate(event)
        results.append({'event_id': event.id, 'timestamp': event.timestamp, 'node_id': event.node_id,
                        'sensor': event.sensor, 'status': event.status, 'severity': event.severity,
                        'alert': message})
    return {'since': iso(start), 'until': iso(end), 'truncated': truncated, 'items': results,
            'settings': {'severity': severity, 'cooldown': cooldown, 'rate': rate}}
