"""Read-only preview of events older than a selected cutoff."""
from services.common import iso, parse_time


def retention_preview(providers, cutoff):
    cutoff = iso(parse_time(cutoff, 'before'))
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        counts = conn.execute('''SELECT COUNT(*) AS events,
            COALESCE(SUM(severity = 'info'), 0) AS info,
            COALESCE(SUM(severity = 'warning'), 0) AS warning,
            COALESCE(SUM(severity = 'critical'), 0) AS critical
            FROM events WHERE julianday(timestamp) < julianday(?)''', (cutoff,)).fetchone()
        reviews = conn.execute('''SELECT COUNT(*) FROM event_reviews r JOIN events e ON e.id=r.event_id
            WHERE julianday(e.timestamp) < julianday(?)''', (cutoff,)).fetchone()[0]
        links = conn.execute('''SELECT COUNT(*) AS links, COUNT(DISTINCT i.incident_id) AS incidents
            FROM incident_events i JOIN events e ON e.id=i.event_id
            WHERE julianday(e.timestamp) < julianday(?)''', (cutoff,)).fetchone()
        unknown = conn.execute('SELECT COUNT(*) FROM events WHERE julianday(timestamp) IS NULL').fetchone()[0]
        oldest = conn.execute('''SELECT timestamp FROM events WHERE julianday(timestamp) < julianday(?)
            ORDER BY julianday(timestamp) ASC LIMIT 1''', (cutoff,)).fetchone()
        newest = conn.execute('''SELECT timestamp FROM events WHERE julianday(timestamp) < julianday(?)
            ORDER BY julianday(timestamp) DESC LIMIT 1''', (cutoff,)).fetchone()
    return {'before': cutoff, 'events': counts['events'],
            'severity': {key: counts[key] for key in ('info', 'warning', 'critical')},
            'reviews': reviews, 'incident_links': links['links'],
            'incidents': links['incidents'], 'invalid_timestamps': unknown,
            'oldest': oldest['timestamp'] if oldest else None, 'newest': newest['timestamp'] if newest else None}
