"""Security insight coverage for repeated denied RFID scans."""
import base64
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

from dashboard_dev import create_app
from services.common import iso

NOW = datetime(2026, 10, 13, 12, tzinfo=timezone.utc)
AUTH = {"Authorization": "Basic " + base64.b64encode(b"admin:dev").decode()}


def test_repeated_denials_are_grouped_by_node_with_bounded_event_links(tmp_path, monkeypatch):
    for key in ("SENTINELAI_DB_PATH", "SENTINELAI_DASHBOARD_USER", "SENTINELAI_DASHBOARD_PASSWORD"):
        monkeypatch.delenv(key, raising=False)
    app = create_app(tmp_path / "insights.db", clock=lambda: NOW)
    store = app.extensions["sentinel_providers"].store
    with store.connection(write=True) as conn:
        conn.execute("DELETE FROM events")
        for node, seconds, status in [
            ("front & side", 3600, "card_denied"),
            ("front & side", 1800, "card_denied"),
            ("front & side", 1, "card_denied"),
            ("front & side", 0, "card_denied"),
            ("front & side", 3601, "card_denied"),
            ("front & side", 10, "card_authorized"),
            ("back", 10, "card_denied"),
            ("back", 20, "card_denied"),
        ]:
            conn.execute(
                "INSERT INTO events (timestamp,node_id,sensor,status,severity,message) VALUES (?,?,?,?,?,?)",
                (iso(NOW - timedelta(seconds=seconds)), node, "rfid_auth", status, "warning", "test"),
            )
    client = app.test_client()
    insights = client.get("/api/v1/insights", headers=AUTH).json
    repeats = [alert for alert in insights["alerts"] if alert["id"].startswith("repeat-denials-")]
    assert len(repeats) == 1
    assert repeats[0]["title"] == "Repeated denied card scans at front & side"
    assert repeats[0]["detail"].startswith("3 denied scans")
    parsed = urlsplit(repeats[0]["href"])
    assert parsed.path == "/events"
    filters = parse_qs(parsed.query)
    assert filters["node_id"] == ["front & side"]
    response = client.get("/api/v1/events?" + parsed.query, headers=AUTH)
    assert response.status_code == 200
    assert response.json["total_matching"] == 3
