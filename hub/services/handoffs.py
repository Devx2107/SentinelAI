"""Saved operator briefings and first-reader acknowledgments."""
import json
import re

from services.common import ServiceError, integer, iso
from services.operations_digest import operations_digest

SUMMARY = 'id, title, author, created_at, period, acknowledged_at, acknowledged_by'
MAX_ID = 2**63 - 1


def field(data, name, maximum):
    value = data.get(name) if isinstance(data, dict) else None
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
        raise ServiceError('invalid_parameter', f'{name} must contain 1 to {maximum} characters.')
    return value.strip()


def detail(conn, handoff_id):
    row = conn.execute(f'SELECT {SUMMARY}, notes, snapshot FROM shift_handoffs WHERE id=?',
                       (handoff_id,)).fetchone()
    if row is None:
        raise ServiceError('not_found', 'Handoff not found.', 404)
    result = dict(row)
    result['snapshot'] = json.loads(result['snapshot'])
    return result


def get_handoff(providers, handoff_id):
    with providers.store.connection() as conn:
        return detail(conn, integer(handoff_id, 'id', maximum=MAX_ID))


def publish_handoff(providers, data):
    title = field(data, 'title', 120)
    author = field(data, 'author', 80)
    notes = field(data, 'notes', 2000)
    period = field(data, 'period', 3)
    request_id = field(data, 'request_id', 32)
    if not re.fullmatch(r'[0-9a-f]{32}', request_id):
        raise ServiceError('invalid_parameter', 'A 32-character hexadecimal request ID is required.')
    # Capture the workload in one read transaction before acquiring the write lock.
    snapshot = operations_digest(providers, period)
    with providers.store.connection(write=True) as conn:
        existing = conn.execute('SELECT id,title,author,notes,period FROM shift_handoffs WHERE request_id=?',
                                (request_id,)).fetchone()
        if existing:
            if tuple(existing)[1:] != (title, author, notes, period):
                raise ServiceError('conflict', 'This request ID already belongs to another briefing.', 409)
            return detail(conn, existing['id']), 200
        row = conn.execute('''INSERT INTO shift_handoffs
            (request_id,title,author,notes,period,created_at,snapshot) VALUES (?,?,?,?,?,?,?)''',
            (request_id, title, author, notes, period, snapshot['generated_at'], json.dumps(snapshot)))
        return detail(conn, row.lastrowid), 201


def list_handoffs(providers, args):
    limit = integer(args.get('limit', 20), 'limit', maximum=100)
    state = args.get('state', 'all')
    if state not in ('all', 'pending', 'acknowledged'):
        raise ServiceError('invalid_parameter', 'Unknown acknowledgment filter.')
    clauses, params = [], []
    if state != 'all':
        clauses.append('acknowledged_at IS NULL' if state == 'pending' else 'acknowledged_at IS NOT NULL')
    if 'cursor' in args:
        clauses.append('id < ?')
        params.append(integer(args['cursor'], 'cursor', maximum=MAX_ID))
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    rows = providers.store.rows(f'SELECT {SUMMARY} FROM shift_handoffs{where} ORDER BY id DESC LIMIT ?',
                                (*params, limit + 1))
    return {'items': rows[:limit], 'next_cursor': rows[limit-1]['id'] if len(rows) > limit else None}


def acknowledge_handoff(providers, handoff_id, data):
    handoff_id = integer(handoff_id, 'id', maximum=MAX_ID)
    reader = field(data, 'reader', 80)
    with providers.store.connection(write=True) as conn:
        conn.execute('''UPDATE shift_handoffs SET acknowledged_at=?, acknowledged_by=?
            WHERE id=? AND acknowledged_at IS NULL''', (iso(providers.clock()), reader, handoff_id))
        item = detail(conn, handoff_id)
        if item['acknowledged_by'] != reader:
            raise ServiceError('already_acknowledged', 'Another reader acknowledged this handoff. Refresh to see it.', 409)
        return item
