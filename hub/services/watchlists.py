"""Shared event filters and recent matching counts."""
import json
from datetime import timedelta

from database.queries.events_query import filters as event_filters
from services.common import ServiceError, iso

FILTER_KEYS = ('node_id', 'sensor', 'severity', 'status', 'q')


def list_watchlists(providers):
    now = providers.clock()
    with providers.store.connection() as conn:
        conn.execute('BEGIN')
        rows = conn.execute('SELECT * FROM event_watchlists ORDER BY id DESC').fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item['filters'] = json.loads(item['filters'])
            item['enabled'] = bool(item['enabled'])
            start = iso(now - timedelta(days=1 if item['period'] == '24h' else 7))
            end = iso(now)
            clauses, params = event_filters({**item['filters'], 'since': start, 'until': end})
            item['count'] = conn.execute('SELECT COUNT(*) FROM events WHERE ' + ' AND '.join(clauses), params).fetchone()[0]
            item['since'], item['until'] = start, end
            items.append(item)
    return {'generated_at': iso(now), 'items': items}


def save_watchlist(providers, data, watchlist_id=None):
    required = {'name', 'filters', 'period', 'enabled'}
    if watchlist_id is not None:
        required.add('revision')
    if (not isinstance(data, dict) or set(data) != required
            or not isinstance(data.get('name'), str) or not data['name'].strip() or len(data['name']) > 80
            or data.get('period') not in ('24h', '7d') or type(data.get('enabled')) is not bool
            or not isinstance(data.get('filters'), dict) or set(data['filters']) != set(FILTER_KEYS)
            or any(not isinstance(data['filters'][key], str) or len(data['filters'][key]) > 128 for key in FILTER_KEYS)
            or data['filters']['severity'] not in ('', 'info', 'warning', 'critical')
            or (watchlist_id is not None and (type(data.get('revision')) is not int
                or not 1 <= data['revision'] < 9223372036854775807))):
        raise ServiceError('invalid_body', 'Provide a valid watchlist name, filters, period, state and revision.')
    normalized = {key: data['filters'][key].strip() for key in FILTER_KEYS}
    event_filters(normalized)
    now = iso(providers.clock())
    with providers.store.connection(write=True) as conn:
        if watchlist_id is None:
            if conn.execute('SELECT COUNT(*) FROM event_watchlists').fetchone()[0] >= 50:
                raise ServiceError('watchlist_limit', 'The hub has reached its limit of 50 watchlists.', 409)
            cursor = conn.execute('''INSERT INTO event_watchlists (name,filters,period,enabled,updated_at)
                VALUES (?,?,?,?,?)''', (data['name'].strip(), json.dumps(normalized), data['period'], int(data['enabled']), now))
            watchlist_id = cursor.lastrowid
        else:
            row = conn.execute('SELECT revision FROM event_watchlists WHERE id=?', (watchlist_id,)).fetchone()
            if row is None:
                raise ServiceError('not_found', 'Watchlist not found.', 404)
            if row['revision'] != data['revision']:
                raise ServiceError('watchlist_conflict', 'This watchlist changed elsewhere. Copy your changes and refresh.', 409)
            conn.execute('''UPDATE event_watchlists SET name=?,filters=?,period=?,enabled=?,revision=revision+1,
                updated_at=? WHERE id=?''', (data['name'].strip(), json.dumps(normalized), data['period'],
                                              int(data['enabled']), now, watchlist_id))
    return {'id': watchlist_id}
