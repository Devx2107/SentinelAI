"""Current fleet state and recent recorded activity."""
from datetime import timedelta
from services.common import iso
from services.devices import shape_device


def fleet_health(providers):
    now = providers.clock()
    start, end = iso(now - timedelta(hours=24)), iso(now)
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        rows = conn.execute('''SELECT d.*,COALESCE(p.display_name,'') AS display_name,
            COALESCE(p.location,'') AS location FROM devices d
            LEFT JOIN device_profiles p ON p.node_id=d.node_id ORDER BY d.node_id''').fetchall()
        activity = {row['node_id']: dict(row) for row in conn.execute('''SELECT node_id, COUNT(*) AS events,
            COALESCE(SUM(severity IN ('warning','critical')),0) AS attention
            FROM events WHERE julianday(timestamp)>=julianday(?) AND julianday(timestamp)<julianday(?)
            GROUP BY node_id''', (start, end))}
        transitions = [dict(row) for row in conn.execute('''SELECT id,node_id,previous_status,status,recorded_at
            FROM device_status_history
            WHERE julianday(recorded_at)>=julianday(?) AND julianday(recorded_at)<julianday(?)
            ORDER BY id DESC LIMIT 30''', (start, end))]
    devices = []
    counts = {'online': 0, 'stale': 0, 'offline': 0}
    for row in rows:
        device = shape_device(row, now, providers.stale_after_seconds)
        counts[device['effective_status']] += 1
        stats = activity.get(device['node_id'], {})
        device['events_24h'] = stats.get('events', 0)
        device['attention_24h'] = stats.get('attention', 0)
        devices.append(device)
    return {'generated_at': end, 'since': start, 'counts': counts, 'devices': devices, 'transitions': transitions}
