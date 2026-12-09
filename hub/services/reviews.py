"""Shared, persistent review workflow for warning and critical events."""
from services.common import ServiceError, integer, iso, parse_time


def list_reviews(providers, args):
    state = args.get('state', 'open')
    if state not in ('open', 'resolved'):
        raise ServiceError('invalid_parameter', 'state must be open or resolved.')
    limit = integer(args.get('limit', 20), 'limit', maximum=100)
    cursor = args.get('cursor')
    cursor = integer(cursor, 'cursor', maximum=9223372036854775807) if cursor is not None else None
    filters = ["e.severity IN ('warning', 'critical')"]
    filter_params = []
    for key in ('sensor', 'node_id'):
        value = args.get(key, '').strip()
        if len(value) > 128:
            raise ServiceError('invalid_parameter', f'{key} must be at most 128 characters.')
        if value:
            filters.append(f'e.{key} = ?')
            filter_params.append(value)
    severity = args.get('severity', '')
    if severity:
        if severity not in ('warning', 'critical'):
            raise ServiceError('invalid_parameter', 'severity must be warning or critical.')
        filters.append('e.severity = ?')
        filter_params.append(severity)
    dates = {}
    for key, operator in (('since', '>='), ('until', '<')):
        if args.get(key):
            dates[key] = parse_time(args[key], key)
            filters.append(f'julianday(e.timestamp) {operator} julianday(?)')
            filter_params.append(iso(dates[key]))
    if len(dates) == 2 and dates['since'] >= dates['until']:
        raise ServiceError('invalid_parameter', 'since must be before until.')
    where = ' AND '.join(filters)
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        counts = dict(conn.execute("""SELECT
            COALESCE(SUM(COALESCE(r.state, 'open') = 'open'), 0) AS open,
            COALESCE(SUM(r.state = 'resolved'), 0) AS resolved
            FROM events e LEFT JOIN event_reviews r ON r.event_id = e.id
            WHERE """ + where, filter_params).fetchone())
        params = [*filter_params, state]
        where_cursor = ''
        if cursor is not None:
            where_cursor = ' AND e.id < ?'
            params.append(cursor)
        params.append(limit + 1)
        rows = conn.execute("""SELECT e.*, COALESCE(r.state, 'open') AS review_state,
            COALESCE(r.note, '') AS review_note, COALESCE(r.revision, 0) AS review_revision,
            r.updated_at AS review_updated_at
            FROM events e LEFT JOIN event_reviews r ON r.event_id = e.id
            WHERE """ + where + " AND COALESCE(r.state, 'open') = ?"
            + where_cursor + ' ORDER BY e.id DESC LIMIT ?', params).fetchall()
    items = [_shape(row) for row in rows[:limit]]
    return {'items': items, 'counts': counts,
            'next_cursor': items[-1]['event']['id'] if len(rows) > limit else None}


def _shape(row):
    row = dict(row)
    review = {'state': row.pop('review_state'), 'note': row.pop('review_note'),
              'revision': row.pop('review_revision'), 'updated_at': row.pop('review_updated_at')}
    return {'event': row, 'review': review}


def save_review(providers, event_id, data):
    if (not isinstance(data, dict) or set(data) != {'state', 'note', 'revision'}
            or data.get('state') not in ('open', 'resolved')
            or not isinstance(data.get('note'), str) or len(data['note']) > 1000
            or type(data.get('revision')) is not int or not 0 <= data['revision'] < 9223372036854775807):
        raise ServiceError('invalid_body', 'Provide a state, note of at most 1000 characters, and non-negative revision.')
    updated_at = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        event = conn.execute('SELECT id, severity FROM events WHERE id = ?', (event_id,)).fetchone()
        if event is None or event['severity'] not in ('warning', 'critical'):
            raise ServiceError('not_found', 'Warning or critical event not found.', 404)
        existing = conn.execute('SELECT revision FROM event_reviews WHERE event_id = ?', (event_id,)).fetchone()
        current = existing['revision'] if existing else 0
        if data['revision'] != current:
            raise ServiceError('review_conflict', 'This review changed elsewhere. Refresh before saving.', 409)
        conn.execute('''INSERT INTO event_reviews (event_id, state, note, revision, updated_at)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(event_id) DO UPDATE SET
            state=excluded.state, note=excluded.note, revision=excluded.revision, updated_at=excluded.updated_at''',
            (event_id, data['state'], data['note'], current + 1, updated_at))
    return {'state': data['state'], 'note': data['note'], 'revision': current + 1,
            'updated_at': updated_at}
