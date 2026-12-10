"""Follow-up tasks for incident cases."""
from services.common import ServiceError, iso


def list_tasks(providers, incident_id):
    with providers.store.connection() as conn:
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        rows = conn.execute('SELECT * FROM incident_tasks WHERE incident_id=? ORDER BY id', (incident_id,)).fetchall()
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
    return dict(task)


def update_task(providers, incident_id, task_id, data):
    if (not isinstance(data, dict) or set(data) != {'completed', 'revision'}
            or type(data.get('completed')) is not bool
            or type(data.get('revision')) is not int or not 1 <= data['revision'] < 9223372036854775807):
        raise ServiceError('invalid_body', 'Provide a completion state and current revision.')
    with providers.store.connection(write=True) as conn:
        task = conn.execute('SELECT * FROM incident_tasks WHERE id=? AND incident_id=?',
                            (task_id, incident_id)).fetchone()
        if task is None:
            raise ServiceError('not_found', 'Task not found.', 404)
        if task['revision'] != data['revision']:
            raise ServiceError('task_conflict', 'This task changed elsewhere. Refresh before updating.', 409)
        conn.execute('UPDATE incident_tasks SET completed=?,revision=revision+1,updated_at=? WHERE id=?',
                     (int(data['completed']), iso(providers.clock()), task_id))
        task = conn.execute('SELECT * FROM incident_tasks WHERE id=?', (task_id,)).fetchone()
    return dict(task)
