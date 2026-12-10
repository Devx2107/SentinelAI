"""Reusable incident task templates and atomic applications."""
import json
import re
from services.common import ServiceError, iso
from services.incident_activity import record_activity


def list_playbooks(providers):
    with providers.store.connection() as conn:
        rows = conn.execute('SELECT * FROM incident_playbooks ORDER BY id DESC').fetchall()
    items = [dict(row) for row in rows]
    for item in items:
        item['steps'] = json.loads(item['steps'])
        item['archived'] = bool(item['archived'])
    return {'items': items}


def save_playbook(providers, data, playbook_id=None):
    keys = {'name', 'description', 'steps', 'archived'}
    if playbook_id is not None:
        keys.add('revision')
    if (not isinstance(data, dict) or set(data) != keys
            or not isinstance(data.get('name'), str) or not data['name'].strip() or len(data['name']) > 80
            or not isinstance(data.get('description'), str) or len(data['description']) > 500
            or type(data.get('archived')) is not bool or not isinstance(data.get('steps'), list)
            or not 1 <= len(data['steps']) <= 20
            or any(not isinstance(step, str) or not step.strip() or len(step) > 500 for step in data['steps'])
            or (playbook_id is not None and (type(data.get('revision')) is not int
                or not 1 <= data['revision'] < 9223372036854775807))):
        raise ServiceError('invalid_body', 'Provide a valid name, description and 1 to 20 task steps.')
    now = iso(providers.clock())
    values = (data['name'].strip(), data['description'], json.dumps([step.strip() for step in data['steps']]),
              int(data['archived']), now)
    with providers.store.connection(write=True) as conn:
        if playbook_id is None:
            if conn.execute('SELECT COUNT(*) FROM incident_playbooks').fetchone()[0] >= 50:
                raise ServiceError('playbook_limit', 'The hub has reached its limit of 50 playbooks.', 409)
            playbook_id = conn.execute('''INSERT INTO incident_playbooks (name,description,steps,archived,updated_at)
                VALUES (?,?,?,?,?)''', values).lastrowid
        else:
            row = conn.execute('SELECT revision FROM incident_playbooks WHERE id=?', (playbook_id,)).fetchone()
            if row is None:
                raise ServiceError('not_found', 'Playbook not found.', 404)
            if row['revision'] != data['revision']:
                raise ServiceError('playbook_conflict', 'This playbook changed elsewhere. Copy your draft and refresh.', 409)
            conn.execute('''UPDATE incident_playbooks SET name=?,description=?,steps=?,archived=?,updated_at=?,
                revision=revision+1 WHERE id=?''', (*values, playbook_id))
    return {'id': playbook_id}


def apply_playbook(providers, incident_id, data):
    if (not isinstance(data, dict) or set(data) != {'playbook_id', 'revision', 'request_id'}
            or type(data.get('playbook_id')) is not int or not 1 <= data['playbook_id'] <= 9223372036854775807
            or type(data.get('revision')) is not int or not 1 <= data['revision'] <= 9223372036854775807
            or not isinstance(data.get('request_id'), str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{16,128}', data['request_id'])):
        raise ServiceError('invalid_body', 'Provide a playbook, revision and request ID.')
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        previous = conn.execute('SELECT * FROM playbook_applications WHERE request_id=?', (data['request_id'],)).fetchone()
        if previous:
            if (previous['incident_id'], previous['playbook_id'], previous['playbook_revision']) != (incident_id, data['playbook_id'], data['revision']):
                raise ServiceError('request_conflict', 'This request ID belongs to another application.', 409)
            return {'task_ids': json.loads(previous['task_ids']), 'replayed': True}
        if conn.execute('SELECT 1 FROM incidents WHERE id=?', (incident_id,)).fetchone() is None:
            raise ServiceError('not_found', 'Incident not found.', 404)
        book = conn.execute('SELECT * FROM incident_playbooks WHERE id=?', (data['playbook_id'],)).fetchone()
        if book is None:
            raise ServiceError('not_found', 'Playbook not found.', 404)
        if book['revision'] != data['revision'] or book['archived']:
            raise ServiceError('playbook_conflict', 'The playbook changed or was archived. Refresh before applying.', 409)
        steps = json.loads(book['steps'])
        count = conn.execute('SELECT COUNT(*) FROM incident_tasks WHERE incident_id=?', (incident_id,)).fetchone()[0]
        if count + len(steps) > 100:
            raise ServiceError('task_limit', 'Applying this playbook would exceed the 100 task limit.', 409)
        ids = []
        for description in steps:
            task_id = conn.execute('''INSERT INTO incident_tasks (incident_id,description,created_at,updated_at)
                VALUES (?,?,?,?)''', (incident_id, description, now, now)).lastrowid
            ids.append(task_id)
            record_activity(conn, incident_id, 'task_created', {'task_id': task_id, 'description': description}, now)
        conn.execute('''INSERT INTO playbook_applications
            (request_id,incident_id,playbook_id,playbook_revision,task_ids,created_at) VALUES (?,?,?,?,?,?)''',
            (data['request_id'], incident_id, data['playbook_id'], data['revision'], json.dumps(ids), now))
        record_activity(conn, incident_id, 'playbook_applied',
                        {'name': book['name'], 'revision': book['revision'], 'task_count': len(ids)}, now)
    return {'task_ids': ids, 'replayed': False}
