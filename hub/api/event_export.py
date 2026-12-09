"""Filtered event CSV download."""
import csv
import io
from threading import BoundedSemaphore

from flask import Blueprint, Response, current_app, request
from database.queries.events_query import filters
from services.common import ServiceError

export_bp = Blueprint('event_export', __name__)
FIELDS = ('id', 'timestamp', 'node_id', 'sensor', 'status', 'severity', 'confidence', 'message')


@export_bp.record_once
def initialize(state):
    state.app.extensions['sentinel_export_slot'] = BoundedSemaphore(1)


def csv_row(values):
    cells = []
    for value in values:
        text = '' if value is None else str(value)
        if text.lstrip().startswith(('=', '+', '-', '@')):
            text = "'" + text
        cells.append(text)
    output = io.StringIO(newline='')
    csv.writer(output, lineterminator='\r\n').writerow(cells)
    return output.getvalue()


@export_bp.get('/events/export')
def export_events():
    from api.v1 import providers
    clauses, params = filters(request.args)
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    store = providers().store
    slot = current_app.extensions['sentinel_export_slot']
    if not slot.acquire(blocking=False):
        raise ServiceError('export_in_progress', 'An event export is already in progress.', 503)
    released = False

    def release():
        nonlocal released
        if not released:
            released = True
            slot.release()

    def generate():
        try:
            with store.connection() as conn:
                conn.execute('BEGIN')
                rows = conn.execute('SELECT ' + ','.join(FIELDS) + ' FROM events' + where + ' ORDER BY id DESC', params)
                yield '\ufeff' + csv_row(FIELDS)
                for row in rows:
                    yield csv_row(row)
        finally:
            release()

    try:
        response = Response(generate(), content_type='text/csv; charset=utf-8',
                            headers={'Content-Disposition': 'attachment; filename="sentinel-events.csv"'})
        response.call_on_close(release)
        return response
    except BaseException:
        release()
        raise
