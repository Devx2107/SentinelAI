"""Bounded search across recorded events, cases and devices."""
from services.common import ServiceError


def global_search(providers, args):
    query = args.get('q', '').strip()
    if not query or len(query) > 120:
        raise ServiceError('invalid_parameter', 'Search requires 1 to 120 characters.')
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        events = [dict(row) for row in conn.execute(
            '''SELECT id,timestamp,node_id,sensor,status,severity,message FROM events
               WHERE instr(lower(message),lower(?)) > 0
               ORDER BY id DESC LIMIT 21''', (query,))]
        incidents = [dict(row) for row in conn.execute(
            '''SELECT id,title,state,updated_at FROM incidents
               WHERE instr(lower(title),lower(?)) > 0 OR instr(lower(note),lower(?)) > 0
               ORDER BY id DESC LIMIT 21''', (query, query))]
        devices = [dict(row) for row in conn.execute(
            '''SELECT d.node_id,d.status,d.last_seen,COALESCE(p.display_name,'') AS display_name,
                      COALESCE(p.location,'') AS location FROM devices d
               LEFT JOIN device_profiles p ON p.node_id=d.node_id
               WHERE instr(lower(d.node_id),lower(?)) > 0 OR instr(lower(COALESCE(p.display_name,'')),lower(?)) > 0
                  OR instr(lower(COALESCE(p.location,'')),lower(?)) > 0
               ORDER BY d.node_id LIMIT 21''', (query, query, query))]
    return {'query': query, 'events': events[:20], 'events_more': len(events) > 20,
            'incidents': incidents[:20], 'incidents_more': len(incidents) > 20,
            'devices': devices[:20], 'devices_more': len(devices) > 20}
