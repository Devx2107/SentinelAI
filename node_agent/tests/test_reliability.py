"""Hardware-free coverage for edge-node reliability and capability reporting."""
import json
import threading

from node_agent.agent import NodeAgent
from node_agent.sensors.polling_sensor import PollingSensor
from node_agent.sensors.simulated import SimulatedBinarySensor
from shared.schemas import HeartbeatPayload
from core.device_registry import DeviceRegistry


class FlakySensor(PollingSensor):
    sensor_type = "flaky"
    poll_interval_seconds = 0.01

    def __init__(self):
        super().__init__("test")
        self.reads = 0

    def read(self):
        self.reads += 1
        if self.reads == 2:
            raise OSError("temporary sensor failure")
        return "clear" if self.reads == 1 else "motion"


def test_polling_recovers_after_sensor_read_failure(caplog):
    sensor = FlakySensor()
    received = []
    notified = threading.Event()
    sensor.on_change(lambda state: (received.append(state), notified.set()))
    try:
        assert notified.wait(2)
        assert received == ["motion"]
        assert "read failed" in caplog.text
    finally:
        sensor.close()


def test_simulated_sensor_emits_each_change_once():
    sensor = SimulatedBinarySensor("test")
    values = []
    sensor.on_change(values.append)
    sensor.set_state("motion")
    sensor.set_state("motion")
    sensor.set_state("clear")
    sensor.close()
    assert values == ["motion", "clear"]


def test_heartbeat_announces_capabilities_and_registry_accepts_legacy_payloads(monkeypatch):
    from core import device_registry
    monkeypatch.setattr(device_registry, "upsert_device", lambda device: None)

    class Client:
        messages = []
        def publish(self, topic, payload, retain=False):
            self.messages.append((topic, payload))

    client = Client()
    agent = NodeAgent("node-1", mqtt_client=client,
                      sensors=[SimulatedBinarySensor("a"), SimulatedBinarySensor("b")])
    agent.send_heartbeat()
    topic, payload = client.messages[0]
    assert HeartbeatPayload.from_json(payload).capabilities == ["simulated"]
    registry = DeviceRegistry()
    registry._on_heartbeat_message(topic, payload)
    assert registry.get("node-1").capabilities == ["simulated"]
    registry._on_heartbeat_message(topic, json.dumps({"node_id": "node-1"}))
    registry._on_heartbeat_message(topic, "invalid json")
    assert registry.get("node-1").capabilities == ["simulated"]
    registry._on_heartbeat_message(topic, json.dumps({"capabilities": []}))
    assert registry.get("node-1").capabilities == []
