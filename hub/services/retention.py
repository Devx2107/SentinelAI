"""Preview and explicitly remove events older than a selected cutoff."""
import hashlib
import json
from services.common import ServiceError, iso, parse_time


def fingerprint(conn, cutoff):
    digest = hashlib.sha256()
    queries = (
        '''SELECT e.* FROM events e WHERE julianday(e.timestamp)<julianday(?) ORDER BY e.id''',
        '''SELECT r.* FROM event_reviews r JOIN events e ON e.id=r.event_id
           WHERE julianday(e.timestamp)<julianday(?) ORDER BY r.event_id''',
        '''SELECT i.* FROM incident_events i JOIN events e ON e.id=i.event_id
           WHERE julianday(e.timestamp)<julianday(?) ORDER BY i.incident_id,i.event_id''',
    )
    for index, query in enumerate(queries):
        digest.update(f'{index}\n'.encode())
        for row in conn.execute(query, (cutoff,)):
            digest.update(json.dumps(list(row), ensure_ascii=True, separators=(',', ':')).encode())
            digest.update(b'\n')
    return digest.hexdigest()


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
        token = fingerprint(conn, cutoff)
    return {'before': cutoff, 'events': counts['events'],
            'severity': {key: counts[key] for key in ('info', 'warning', 'critical')},
            'reviews': reviews, 'incident_links': links['links'],
            'incidents': links['incidents'], 'invalid_timestamps': unknown,
            'oldest': oldest['timestamp'] if oldest else None, 'newest': newest['timestamp'] if newest else None,
            'fingerprint': token}


def purge_events(providers, data):
    if (not isinstance(data, dict) or set(data) != {'before', 'fingerprint', 'confirmation'}
            or not isinstance(data.get('fingerprint'), str) or len(data['fingerprint']) != 64
            or data.get('confirmation') != 'DELETE'):
        raise ServiceError('invalid_body', 'Provide the preview cutoff, fingerprint and DELETE confirmation.')
    cutoff = iso(parse_time(data['before'], 'before'))
    with providers.store.connection(write=True) as conn:
        if fingerprint(conn, cutoff) != data['fingerprint']:
            raise ServiceError('preview_changed', 'The records changed. Refresh the preview before deleting.', 409)
        count = conn.execute('SELECT COUNT(*) FROM events WHERE julianday(timestamp)<julianday(?)', (cutoff,)).fetchone()[0]
        conn.execute('DELETE FROM events WHERE julianday(timestamp)<julianday(?)', (cutoff,))
    return {'deleted_events': count, 'before': cutoff}
