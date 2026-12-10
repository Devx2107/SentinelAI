"""Activity aggregates for the dashboard."""
from datetime import timedelta

from services.common import ServiceError, iso


def activity_analysis(providers, period):
    durations = {'24h': 1, '7d': 7, '30d': 30}
    if period not in durations:
        raise ServiceError('invalid_parameter', 'range must be 24h, 7d or 30d.')
    end = providers.clock()
    start = end - timedelta(days=durations[period])
    params = (iso(start), iso(end))
    where = 'julianday(timestamp) >= julianday(?) AND julianday(timestamp) < julianday(?)'
    bucket = '%Y-%m-%dT%H:00:00Z' if period == '24h' else '%Y-%m-%d'
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        total = conn.execute('SELECT COUNT(*) FROM events WHERE ' + where, params).fetchone()[0]
        severity = [dict(row) for row in conn.execute(
            'SELECT severity, COUNT(*) AS count FROM events WHERE ' + where +
            ' GROUP BY severity ORDER BY count DESC, severity', params)]
        devices = [dict(row) for row in conn.execute(
            'SELECT node_id, COUNT(*) AS count FROM events WHERE ' + where +
            ' GROUP BY node_id ORDER BY count DESC, node_id LIMIT 20', params)]
        sensors = [dict(row) for row in conn.execute(
            'SELECT sensor, COUNT(*) AS count FROM events WHERE ' + where +
            ' GROUP BY sensor ORDER BY count DESC, sensor LIMIT 20', params)]
        trend = [dict(row) for row in conn.execute(
            'SELECT strftime(?, timestamp) AS bucket, COUNT(*) AS count FROM events WHERE ' + where +
            ' GROUP BY bucket ORDER BY bucket', (bucket, *params))]
    return {'range': period, 'since': iso(start), 'until': iso(end), 'total': total,
            'severity': severity, 'devices': devices, 'sensors': sensors, 'trend': trend}
