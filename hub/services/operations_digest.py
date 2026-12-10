"""Read-only operating summary from one SQLite snapshot."""
from datetime import timedelta
from services.common import ServiceError, iso


def operations_digest(providers, period):
    days = {'24h': 1, '7d': 7, '30d': 30}
    if period not in days:
        raise ServiceError('invalid_parameter', 'range must be 24h, 7d or 30d.')
    now = providers.clock()
    start, end = iso(now - timedelta(days=days[period])), iso(now)
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        events = dict(conn.execute('''SELECT COUNT(*) AS total,
            COALESCE(SUM(severity='warning'),0) AS warning,
            COALESCE(SUM(severity='critical'),0) AS critical
            FROM events WHERE julianday(timestamp)>=julianday(?) AND julianday(timestamp)<julianday(?)''',
            (start, end)).fetchone())
        top_devices = [dict(row) for row in conn.execute('''SELECT node_id, COUNT(*) AS count
            FROM events WHERE julianday(timestamp)>=julianday(?) AND julianday(timestamp)<julianday(?)
            GROUP BY node_id ORDER BY count DESC, node_id LIMIT 5''', (start, end))]
        reviews = dict(conn.execute('''SELECT COUNT(*) AS open FROM events e
            LEFT JOIN event_reviews r ON r.event_id=e.id
            WHERE e.severity IN ('warning','critical') AND COALESCE(r.state,'open')='open' ''').fetchone())
        cases = dict(conn.execute('''SELECT COALESCE(SUM(state='open'),0) AS open,
            COALESCE(SUM(state='closed'),0) AS closed FROM incidents''').fetchone())
        tasks = dict(conn.execute('''SELECT COALESCE(SUM(t.completed=0),0) AS open,
            COALESCE(SUM(t.completed=0 AND julianday(s.due_at)<julianday(?)),0) AS overdue
            FROM incident_tasks t LEFT JOIN incident_task_schedule s ON s.task_id=t.id''', (end,)).fetchone())
        recent = [dict(row) for row in conn.execute('''SELECT id,title,state,updated_at FROM incidents
            WHERE julianday(updated_at)>=julianday(?) AND julianday(updated_at)<julianday(?)
            ORDER BY julianday(updated_at) DESC, id DESC LIMIT 10''', (start, end))]
    return {'format_version': 1, 'generated_at': end, 'range': period, 'since': start, 'until': end,
            'events': events, 'top_devices': top_devices, 'open_reviews': reviews['open'],
            'cases': cases, 'tasks': tasks, 'recent_cases': recent}
