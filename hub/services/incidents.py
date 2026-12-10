"""Operator-managed incident cases and their recorded events."""
import json
from services.common import ServiceError, integer, iso
from services.incident_triage import PRIORITIES
from services.incident_activity import record_activity


def list_incidents(providers, args=None):
    args = args or {}
    limit = integer(args.get('limit', 200), 'limit', maximum=200)
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    state = args.get('state', '')
    search = args.get('q', '').strip()
    priority = args.get('priority', '')
    category = args.get('category', '').strip()
    if state not in ('', 'open', 'closed') or len(search) > 120 or priority not in ('', *PRIORITIES) or len(category) > 64:
        raise ServiceError('invalid_parameter', 'Provide valid state, priority, title and category filters.')
    clauses, params = [], []
    if state:
        clauses.append('state = ?')
        params.append(state)
    if search:
        clauses.append('instr(lower(title), lower(?)) > 0')
        params.append(search)
    if priority:
        clauses.append("COALESCE((SELECT priority FROM incident_triage WHERE incident_id=incidents.id),'unassigned') = ?")
        params.append(priority)
    if category:
        clauses.append("instr(lower(COALESCE((SELECT category FROM incident_triage WHERE incident_id=incidents.id),'')),lower(?)) > 0")
        params.append(category)
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        total = conn.execute('SELECT COUNT(*) FROM incidents' + where, params).fetchone()[0]
        page_clauses = clauses + (['id < ?'] if cursor is not None else [])
        page_params = params + ([cursor] if cursor is not None else [])
        page_where = ' WHERE ' + ' AND '.join(page_clauses) if page_clauses else ''
        rows = conn.execute('SELECT * FROM incidents' + page_where + ' ORDER BY id DESC LIMIT ?',
                            [*page_params, limit + 1]).fetchall()
        has_more = len(rows) > limit
        rows = rows[:limit]
        result = []
        for row in rows:
            case = dict(row)
            triage = conn.execute('SELECT priority,category FROM incident_triage WHERE incident_id=?', (row['id'],)).fetchone()
            case['priority'] = triage['priority'] if triage else 'unassigned'
            case['category'] = triage['category'] if triage else ''
            case['events'] = [dict(event) for event in conn.execute(
                """SELECT e.* FROM events e JOIN incident_events i ON i.event_id=e.id
                   WHERE i.incident_id=? ORDER BY e.id DESC""", (row['id'],))]
            result.append(case)
    return {'incidents': result, 'total_matching': total,
            'next_cursor': result[-1]['id'] if has_more else None}


def incident_history(providers, incident_id, args):
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    with providers.store.connection() as conn:
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        rows = conn.execute(
            'SELECT revision,title,state,note,event_ids,updated_at FROM incident_history '
            'WHERE incident_id=? AND (? IS NULL OR revision < ?) ORDER BY revision DESC LIMIT 51',
            (incident_id, cursor, cursor)).fetchall()
    items = [dict(row) for row in rows[:50]]
    for item in items:
        item['event_ids'] = json.loads(item['event_ids'])
    return {'items': items, 'next_cursor': items[-1]['revision'] if len(rows) > 50 else None}


def get_incident(providers, incident_id):
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        row = conn.execute('SELECT * FROM incidents WHERE id=?', (incident_id,)).fetchone()
        if row is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        result = dict(row)
        result['events'] = [dict(event) for event in conn.execute(
            '''SELECT e.* FROM events e JOIN incident_events i ON i.event_id=e.id
               WHERE i.incident_id=? ORDER BY e.id DESC''', (incident_id,))]
    return result


def related_events(providers, incident_id, args):
    minutes = integer(args.get('minutes', 15), 'minutes', maximum=1440)
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        anchors = conn.execute('''SELECT COUNT(*) FROM incident_events i JOIN events e ON e.id=i.event_id
            WHERE i.incident_id=? AND julianday(e.timestamp) IS NOT NULL''', (incident_id,)).fetchone()[0]
        rows = conn.execute('''SELECT e.* FROM events e
            WHERE (? IS NULL OR e.id < ?)
            AND e.node_id IN (SELECT anchor.node_id FROM incident_events x
                JOIN events anchor ON anchor.id=x.event_id WHERE x.incident_id=?)
            AND NOT EXISTS (SELECT 1 FROM incident_events x WHERE x.incident_id=? AND x.event_id=e.id)
            AND EXISTS (SELECT 1 FROM incident_events x JOIN events anchor ON anchor.id=x.event_id
                WHERE x.incident_id=? AND anchor.node_id=e.node_id
                AND julianday(e.timestamp) BETWEEN julianday(anchor.timestamp, '-' || ? || ' minutes')
                    AND julianday(anchor.timestamp, '+' || ? || ' minutes'))
            ORDER BY e.id DESC LIMIT 21''',
            (cursor, cursor, incident_id, incident_id, incident_id, minutes, minutes)).fetchall()
    items = [dict(row) for row in rows[:20]]
    return {'items': items, 'anchors': anchors,
            'next_cursor': items[-1]['id'] if len(rows) > 20 else None}


def incident_report(providers, incident_id):
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        row = conn.execute('SELECT * FROM incidents WHERE id=?', (incident_id,)).fetchone()
        if row is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        incident = dict(row)
        triage = conn.execute('SELECT priority,category,revision,updated_at FROM incident_triage WHERE incident_id=?',
                              (incident_id,)).fetchone()
        events = [dict(event) for event in conn.execute(
            '''SELECT e.* FROM events e JOIN incident_events i ON i.event_id=e.id
               WHERE i.incident_id=? ORDER BY e.id DESC''', (incident_id,))]
        history = [dict(entry) for entry in conn.execute(
            '''SELECT revision,title,state,note,event_ids,updated_at FROM incident_history
               WHERE incident_id=? ORDER BY revision DESC''', (incident_id,))]
        tasks = [dict(task) for task in conn.execute('''SELECT t.*,s.due_at FROM incident_tasks t
            LEFT JOIN incident_task_schedule s ON s.task_id=t.id
            WHERE t.incident_id=? ORDER BY t.id''', (incident_id,))]
        activity = [dict(row) for row in conn.execute('''SELECT id,kind,details,created_at FROM incident_activity
            WHERE incident_id=? ORDER BY id DESC''', (incident_id,))]
    for entry in history:
        entry['event_ids'] = json.loads(entry['event_ids'])
    for entry in activity:
        entry['details'] = json.loads(entry['details'])
    return {'format_version': 1, 'generated_at': iso(providers.clock()),
            'incident': incident, 'events': events, 'history': history, 'tasks': tasks, 'activity': activity,
            'triage': dict(triage) if triage else {'priority': 'unassigned', 'category': '', 'revision': 0, 'updated_at': None}}


def save_incident(providers, data, incident_id=None):
    keys = {'title', 'state', 'note', 'event_ids'}
    if incident_id is not None:
        keys.add('revision')
    if (not isinstance(data, dict) or set(data) != keys
            or not isinstance(data.get('title'), str) or not data['title'].strip()
            or len(data['title']) > 120 or data.get('state') not in ('open', 'closed')
            or not isinstance(data.get('note'), str) or len(data['note']) > 4000
            or not isinstance(data.get('event_ids'), list) or len(data['event_ids']) > 100
            or any(type(item) is not int or item < 1 or item > 9223372036854775807 for item in data['event_ids'])
            or len(set(data['event_ids'])) != len(data['event_ids'])
            or (incident_id is not None and (type(data.get('revision')) is not int or data['revision'] < 1))):
        raise ServiceError('invalid_body', 'Provide a title, state, note, and up to 100 distinct event IDs.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        existing = None
        if incident_id is not None:
            existing = conn.execute('SELECT * FROM incidents WHERE id=?', (incident_id,)).fetchone()
            if existing is None:
                raise ServiceError('not_found', 'Incident not found.', 404)
            if existing['revision'] != data['revision']:
                raise ServiceError('incident_conflict', 'This incident changed elsewhere. Copy your draft and refresh.', 409)
        for event_id in data['event_ids']:
            if conn.execute('SELECT 1 FROM events WHERE id=?', (event_id,)).fetchone() is None:
                raise ServiceError('invalid_body', f'Event {event_id} does not exist.')
        if incident_id is None:
            cursor = conn.execute(
                'INSERT INTO incidents (title,state,note,created_at,updated_at) VALUES (?,?,?,?,?)',
                (data['title'].strip(), data['state'], data['note'], now, now))
            incident_id = cursor.lastrowid
        else:
            previous_ids = [row['event_id'] for row in conn.execute(
                'SELECT event_id FROM incident_events WHERE incident_id=? ORDER BY event_id', (incident_id,))]
            conn.execute('''INSERT OR IGNORE INTO incident_history
                (incident_id,revision,title,state,note,event_ids,updated_at) VALUES (?,?,?,?,?,?,?)''',
                (incident_id, existing['revision'], existing['title'], existing['state'],
                 existing['note'], json.dumps(previous_ids), existing['updated_at']))
            conn.execute('UPDATE incidents SET title=?,state=?,note=?,revision=revision+1,updated_at=? WHERE id=?',
                         (data['title'].strip(), data['state'], data['note'], now, incident_id))
            conn.execute('DELETE FROM incident_events WHERE incident_id=?', (incident_id,))
        conn.executemany('INSERT INTO incident_events (incident_id,event_id) VALUES (?,?)',
                         [(incident_id, event_id) for event_id in data['event_ids']])
        revision = existing['revision'] + 1 if existing is not None else 1
        conn.execute('''INSERT INTO incident_history
            (incident_id,revision,title,state,note,event_ids,updated_at) VALUES (?,?,?,?,?,?,?)''',
            (incident_id, revision, data['title'].strip(), data['state'], data['note'],
             json.dumps(sorted(data['event_ids'])), now))
        record_activity(conn, incident_id, 'case_created' if existing is None else 'case_updated',
                        {'revision': revision, 'state': data['state'], 'event_count': len(data['event_ids'])}, now)
    return {'id': incident_id}
