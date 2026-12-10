"""Dashboard v2 REST routes. Hardware/live providers are never imported here."""
import sqlite3
from flask import Blueprint, current_app, jsonify, request
from werkzeug.exceptions import HTTPException

from api.auth import require_auth
from services.common import ServiceError
from services.devices import device_status_history, get_device, list_devices
from services.events import list_events
from services.overview import overview
from services.rfid import create_card, list_cards, patch_card
from services.stats import entry_stats, event_summary
from services.system import system_status
from services.insights import security_insights
from services.reviews import list_reviews, save_review
from services.incidents import get_incident, incident_history, incident_report, list_incidents, related_events, save_incident
from services.retention import purge_events, retention_preview
from services.activity_analysis import activity_analysis
from services.notification_preview import notification_preview
from services.search import global_search
from services.incident_tasks import create_task, list_tasks, task_queue, update_task
from services.handoffs import acknowledge_handoff, get_handoff, list_handoffs, publish_handoff
from services.operations_digest import operations_digest
from services.incident_triage import get_triage, save_triage
from services.incident_activity import list_activity
from services.fleet_health import fleet_health
from services.watchlists import list_watchlists, save_watchlist
from services.device_profiles import get_profile, save_profile
from services.device_groups import list_groups, save_group
from services.playbooks import apply_playbook, list_playbooks, save_playbook
from services.notification_delivery import get_test, list_delivery, recent_tests, request_test

api_v1 = Blueprint('api_v1', __name__, url_prefix='/api/v1')
from api.stream import stream_bp, StreamSlots
api_v1.register_blueprint(stream_bp)
from api.backup import backup_bp
api_v1.register_blueprint(backup_bp)
from api.event_export import export_bp
api_v1.register_blueprint(export_bp)


@api_v1.record_once
def initialize(state):
    state.app.extensions['sentinel_stream_slots'] = StreamSlots()
    from api.rate_limit import WriteLimiter
    state.app.extensions['sentinel_write_limiter'] = WriteLimiter()
    state.app.extensions['sentinel_notification_test_limiter'] = WriteLimiter(limit=3)


def providers():
    value = current_app.extensions.get('sentinel_providers')
    if value is None:
        raise ServiceError('providers_unavailable', 'Dashboard providers are not configured; use the demo runner until live integration.', 503)
    return value


@api_v1.before_request
def authenticate():
    if request.endpoint != 'api_v1.health':
        require_auth()
    if request.method in ('POST', 'PATCH') and (request.path.startswith('/api/v1/rfid/') or request.path.startswith('/api/v1/reviews/') or request.path.startswith('/api/v1/incidents') or request.path.startswith('/api/v1/watchlists') or request.path.startswith('/api/v1/retention/') or request.path.startswith('/api/v1/devices/') or request.path.startswith('/api/v1/device-groups') or request.path.startswith('/api/v1/playbooks') or request.path.startswith('/api/v1/handoffs')):
        current_app.extensions['sentinel_write_limiter'].check(request.remote_addr or 'unknown')


@api_v1.after_request
def response_headers(response):
    if response.mimetype != 'text/event-stream':
        response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Frame-Options'] = 'DENY'
    return response


@api_v1.errorhandler(ServiceError)
def service_error(error):
    response = jsonify(error={'code': error.code, 'message': error.message})
    response.status_code = error.status
    if error.status == 401:
        response.headers['WWW-Authenticate'] = 'Basic realm="SentinelAI Dashboard", charset="UTF-8"'
    if error.status == 429:
        response.headers['Retry-After'] = '60'
    return response


@api_v1.errorhandler(sqlite3.Error)
def database_error(error):
    current_app.logger.warning('Dashboard database unavailable: %s', type(error).__name__)
    return service_error(ServiceError('database_unavailable', 'Dashboard database is unavailable.', 503))


@api_v1.errorhandler(HTTPException)
def http_error(error):
    return service_error(ServiceError('invalid_request', error.name, error.code))


@api_v1.errorhandler(Exception)
def internal_error(error):
    current_app.logger.exception('Dashboard request failed')
    return service_error(ServiceError('internal_error', 'The request could not be completed. Please retry.', 500))


@api_v1.get('/health')
def health():
    p = providers()
    try:
        p.store.rows('SELECT id FROM events LIMIT 1')
        db_ok = True
    except sqlite3.Error:
        db_ok = False
    return jsonify(status='ok' if db_ok else 'degraded', node_id=p.node_id,
                   uptime_seconds=p.uptime(), db_ok=db_ok, version='dashboard-v2'), 200 if db_ok else 503


@api_v1.get('/overview')
def get_overview():
    return jsonify(overview(providers()))


@api_v1.get('/retention/preview')
def preview_retention():
    return jsonify(retention_preview(providers(), request.args.get('before')))


@api_v1.post('/retention/purge')
def purge_retention():
    return jsonify(purge_events(providers(), body()))


@api_v1.get('/insights')
def insights():
    return jsonify(security_insights(providers()))


@api_v1.get('/activity-analysis')
def get_activity_analysis():
    return jsonify(activity_analysis(providers(), request.args.get('range', '24h')))


@api_v1.get('/notifications/preview')
def preview_notifications():
    return jsonify(notification_preview(providers(), request.args))


@api_v1.get('/notifications/delivery')
def notification_delivery():
    return jsonify(list_delivery(providers(), request.args))


@api_v1.get('/notifications/tests')
def notification_tests():
    return jsonify(recent_tests(providers()))


@api_v1.get('/notifications/tests/<test_id>')
def notification_test(test_id):
    return jsonify(get_test(providers(), test_id))


@api_v1.post('/notifications/tests')
def create_notification_test():
    current_app.extensions['sentinel_notification_test_limiter'].check(request.remote_addr or 'unknown')
    return jsonify(request_test(providers(), body()))


@api_v1.get('/search')
def search():
    return jsonify(global_search(providers(), request.args))


@api_v1.get('/playbooks')
def playbooks():
    return jsonify(list_playbooks(providers()))


@api_v1.post('/playbooks')
def create_playbook():
    return jsonify(save_playbook(providers(), body())), 201


@api_v1.patch('/playbooks/<int:playbook_id>')
def update_playbook(playbook_id):
    return jsonify(save_playbook(providers(), body(), playbook_id))


@api_v1.post('/incidents/<int:incident_id>/playbook-applications')
def apply_incident_playbook(incident_id):
    return jsonify(apply_playbook(providers(), incident_id, body()))


@api_v1.get('/watchlists')
def watchlists():
    return jsonify(list_watchlists(providers()))


@api_v1.post('/watchlists')
def create_watchlist():
    return jsonify(save_watchlist(providers(), body())), 201


@api_v1.patch('/watchlists/<int:watchlist_id>')
def update_watchlist(watchlist_id):
    return jsonify(save_watchlist(providers(), body(), watchlist_id))


@api_v1.get('/handoffs')
def handoffs():
    return jsonify(list_handoffs(providers(), request.args))


@api_v1.post('/handoffs')
def create_handoff():
    item, status = publish_handoff(providers(), body())
    return jsonify(item), status


@api_v1.get('/handoffs/<int:handoff_id>')
def read_handoff(handoff_id):
    return jsonify(get_handoff(providers(), handoff_id))


@api_v1.post('/handoffs/<int:handoff_id>/acknowledge')
def acknowledge_shift(handoff_id):
    return jsonify(acknowledge_handoff(providers(), handoff_id, body()))


@api_v1.get('/operations-digest')
def get_operations_digest():
    return jsonify(operations_digest(providers(), request.args.get('range', '24h')))


@api_v1.get('/tasks')
def tasks():
    return jsonify(task_queue(providers(), request.args))


@api_v1.get('/reviews')
def reviews():
    return jsonify(list_reviews(providers(), request.args))


@api_v1.get('/incidents')
def incidents():
    return jsonify(list_incidents(providers(), request.args))


@api_v1.post('/incidents')
def create_incident():
    return jsonify(save_incident(providers(), body())), 201


@api_v1.get('/incidents/<int:incident_id>/history')
def get_incident_history(incident_id):
    return jsonify(incident_history(providers(), incident_id, request.args))


@api_v1.get('/incidents/<int:incident_id>/activity')
def incident_activity(incident_id):
    return jsonify(list_activity(providers(), incident_id, request.args))


@api_v1.get('/incidents/<int:incident_id>/triage')
def incident_triage(incident_id):
    return jsonify(get_triage(providers(), incident_id))


@api_v1.patch('/incidents/<int:incident_id>/triage')
def update_incident_triage(incident_id):
    return jsonify(save_triage(providers(), incident_id, body()))


@api_v1.get('/incidents/<int:incident_id>/related-events')
def incident_related_events(incident_id):
    return jsonify(related_events(providers(), incident_id, request.args))


@api_v1.get('/incidents/<int:incident_id>')
def incident_detail(incident_id):
    return jsonify(get_incident(providers(), incident_id))


@api_v1.get('/incidents/<int:incident_id>/tasks')
def incident_tasks(incident_id):
    return jsonify(list_tasks(providers(), incident_id))


@api_v1.post('/incidents/<int:incident_id>/tasks')
def add_incident_task(incident_id):
    return jsonify(create_task(providers(), incident_id, body())), 201


@api_v1.patch('/incidents/<int:incident_id>/tasks/<int:task_id>')
def update_incident_task(incident_id, task_id):
    return jsonify(update_task(providers(), incident_id, task_id, body()))


@api_v1.get('/incidents/<int:incident_id>/report')
def get_incident_report(incident_id):
    response = jsonify(incident_report(providers(), incident_id))
    response.headers['Content-Disposition'] = f'attachment; filename="sentinel-incident-{incident_id}.json"'
    return response


@api_v1.patch('/incidents/<int:incident_id>')
def update_incident(incident_id):
    return jsonify(save_incident(providers(), body(), incident_id))


@api_v1.patch('/reviews/<int:event_id>')
def update_review(event_id):
    return jsonify(save_review(providers(), event_id, body()))


@api_v1.get('/devices')
def devices():
    return jsonify(devices=list_devices(providers()))


@api_v1.get('/fleet-health')
def get_fleet_health():
    return jsonify(fleet_health(providers()))


@api_v1.get('/device-groups')
def device_groups():
    return jsonify(list_groups(providers()))


@api_v1.post('/device-groups')
def create_device_group():
    return jsonify(save_group(providers(), body())), 201


@api_v1.patch('/device-groups/<int:group_id>')
def update_device_group(group_id):
    return jsonify(save_group(providers(), body(), group_id))


@api_v1.get('/devices/<node_id>')
def device(node_id):
    return jsonify(get_device(providers(), node_id))


@api_v1.get('/devices/<node_id>/status-history')
def device_history(node_id):
    return jsonify(device_status_history(providers(), node_id, request.args))


@api_v1.get('/devices/<node_id>/profile')
def device_profile(node_id):
    return jsonify(get_profile(providers(), node_id))


@api_v1.patch('/devices/<node_id>/profile')
def update_device_profile(node_id):
    return jsonify(save_profile(providers(), node_id, body()))


@api_v1.get('/events')
def events():
    return jsonify(list_events(providers(), request.args))


@api_v1.get('/events/summary')
def summary():
    return jsonify(event_summary(providers(), request.args.get('range', '24h'), request.args.get('bucket', 'hour')))


@api_v1.get('/rfid/cards')
def cards():
    return jsonify(cards=list_cards(providers()))


def body():
    # Limit actual reads too, including requests without Content-Length.
    raw = request.stream.read(16385)
    if len(raw) > 16384:
        raise ServiceError('request_too_large', 'Requests are limited to 16 KiB.', 413)
    try:
        return current_app.json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise ServiceError('invalid_body', 'Request must contain valid JSON.', 400) from None


@api_v1.post('/rfid/cards')
def add_card():
    return jsonify(create_card(providers(), body())), 201


@api_v1.patch('/rfid/cards/<card_uid>')
def edit_card(card_uid):
    return jsonify(patch_card(providers(), card_uid, body()))


@api_v1.get('/rfid/activity')
def activity():
    return jsonify(events=list_events(providers(), {'sensor': 'rfid_auth', 'limit': request.args.get('limit', 50)})['events'])


@api_v1.get('/entry-monitor/stats')
def entry():
    return jsonify(entry_stats(providers(), request.args.get('range', '24h')))


@api_v1.get('/system')
def system():
    return jsonify(system_status(providers()))


@api_v1.get('/readiness')
def readiness():
    p = providers()
    if p.mode == 'demo':
        checks = [dict(name='Dashboard & API', ok=True, detail='Demo environment; synthetic events are enabled by the runner.'),
                  dict(name='Raspberry Pi hardware', ok=False, detail='Not connected in demo mode.'),
                  dict(name='RFID reader', ok=False, detail='Configure a physical reader adapter on the Pi.')]
    else:
        checks = current_app.extensions.get('sentinel_readiness', []) + [dict(name='MQTT broker', ok=bool(p.connection.current()['mqtt_connected']), detail='Current broker connection state.')]
        reader = current_app.extensions.get('sentinel_reader')
        if reader is not None and hasattr(reader, 'ready'):
            checks = [{**c, 'ok': reader.ready, 'detail': 'Reader polling is active.' if reader.ready else 'Reader polling failed; check the hub logs and wiring.'} if c['name'] == 'RFID reader' else c for c in checks]
    return jsonify(checks=checks)


@api_v1.route('/<path:unknown>', methods=['GET', 'POST', 'PATCH', 'DELETE', 'PUT'])
def unknown_route(unknown):
    raise ServiceError('not_found', 'API endpoint not found.', 404)
