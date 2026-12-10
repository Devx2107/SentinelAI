"""Follow-up tasks for incident cases."""
from services.common import ServiceError, integer, iso, parse_time
from services.incident_activity import record_activity


def task_queue(providers, args):
    status = args.get('status', 'open')
    case_state = args.get('case_state', '')
    search = args.get('q', '').strip()
    if status not in ('open', 'completed', 'all', 'overdue') or case_state not in ('', 'open', 'closed') or len(search) > 120:
        raise ServiceError('invalid_parameter', 'Provide valid task and case states and search text of at most 120 characters.')
    limit = integer(args.get('limit', 20), 'limit', maximum=100)
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    filters, params = [], []
    if case_state:
        filters.append('i.state = ?')
        params.append(case_state)
    if search:
        filters.append('(instr(lower(t.description), lower(?)) > 0 OR instr(lower(i.title), lower(?)) > 0)')
        params.extend((search, search))
    where = ' WHERE ' + ' AND '.join(filters) if filters else ''
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        counts = dict(conn.execute('''SELECT COALESCE(SUM(t.completed=0),0) AS open,
            COALESCE(SUM(t.completed=1),0) AS completed FROM incident_tasks t
            JOIN incidents i ON i.id=t.incident_id''' + where, params).fetchone())
        if status == 'overdue':
            filters.append('t.completed = 0 AND julianday(s.due_at) < julianday(?)')
            params.append(iso(providers.clock()))
        elif status != 'all':
            filters.append('t.completed = ?')
            params.append(0 if status == 'open' else 1)
        if cursor is not None:
            filters.append('t.id < ?')
            params.append(cursor)
        page_where = ' WHERE ' + ' AND '.join(filters) if filters else ''
        rows = conn.execute('''SELECT t.*,s.due_at,i.title AS incident_title,i.state AS incident_state
            FROM incident_tasks t JOIN incidents i ON i.id=t.incident_id
            LEFT JOIN incident_task_schedule s ON s.task_id=t.id''' + page_where +
            ' ORDER BY t.id DESC LIMIT ?', [*params, limit + 1]).fetchall()
    items = [dict(row) for row in rows[:limit]]
    return {'items': items, 'counts': counts,
            'next_cursor': items[-1]['id'] if len(rows) > limit else None}


def list_tasks(providers, incident_id):
    with providers.store.connection() as conn:
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        rows = conn.execute('''SELECT t.*,s.due_at FROM incident_tasks t
            LEFT JOIN incident_task_schedule s ON s.task_id=t.id
            WHERE t.incident_id=? ORDER BY t.id''', (incident_id,)).fetchall()
    return {'tasks': [dict(row) for row in rows]}


def create_task(providers, incident_id, data):
    if (not isinstance(data, dict) or set(data) != {'description'}
            or not isinstance(data.get('description'), str) or not data['description'].strip()
            or len(data['description']) > 500):
        raise ServiceError('invalid_body', 'Provide a task description of 1 to 500 characters.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        count = conn.execute('SELECT COUNT(*) FROM incident_tasks WHERE incident_id=?', (incident_id,)).fetchone()[0]
        if count >= 100:
            raise ServiceError('task_limit', 'This case has reached its limit of 100 tasks.', 409)
        cursor = conn.execute('''INSERT INTO incident_tasks (incident_id,description,created_at,updated_at)
            VALUES (?,?,?,?)''', (incident_id, data['description'].strip(), now, now))
        task = conn.execute('SELECT * FROM incident_tasks WHERE id=?', (cursor.lastrowid,)).fetchone()
        record_activity(conn, incident_id, 'task_created',
                        {'task_id': task['id'], 'description': task['description']}, now)
    return dict(task)


def update_task(providers, incident_id, task_id, data):
    if (not isinstance(data, dict) or set(data) not in ({'completed', 'revision'}, {'due_at', 'revision'})
            or ('completed' in data and type(data['completed']) is not bool)
            or type(data.get('revision')) is not int or not 1 <= data['revision'] < 9223372036854775807):
        raise ServiceError('invalid_body', 'Provide a completion state or due date and current revision.')
    due_at = data.get('due_at')
    if 'due_at' in data and due_at is not None:
        due_at = iso(parse_time(due_at, 'due_at'))
    with providers.store.connection(write=True) as conn:
        task = conn.execute('SELECT * FROM incident_tasks WHERE id=? AND incident_id=?',
                            (task_id, incident_id)).fetchone()
        if task is None:
            raise ServiceError('not_found', 'Task not found.', 404)
        if task['revision'] != data['revision']:
            raise ServiceError('task_conflict', 'This task changed elsewhere. Refresh before updating.', 409)
        now = iso(providers.clock())
        if 'completed' in data:
            conn.execute('UPDATE incident_tasks SET completed=?,revision=revision+1,updated_at=? WHERE id=?',
                         (int(data['completed']), now, task_id))
        else:
            if due_at is None:
                conn.execute('DELETE FROM incident_task_schedule WHERE task_id=?', (task_id,))
            else:
                conn.execute('''INSERT INTO incident_task_schedule (task_id,due_at) VALUES (?,?)
                    ON CONFLICT(task_id) DO UPDATE SET due_at=excluded.due_at''', (task_id, due_at))
            conn.execute('UPDATE incident_tasks SET revision=revision+1,updated_at=? WHERE id=?',
                         (now, task_id))
        details = {'task_id': task_id, 'description': task['description']}
        details.update({'completed': data['completed']} if 'completed' in data else {'due_at': due_at})
        record_activity(conn, incident_id, 'task_status_updated' if 'completed' in data else 'task_due_updated', details, now)
        task = conn.execute('''SELECT t.*,s.due_at FROM incident_tasks t
            LEFT JOIN incident_task_schedule s ON s.task_id=t.id WHERE t.id=?''', (task_id,)).fetchone()
    return dict(task)
