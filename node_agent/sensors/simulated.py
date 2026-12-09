"""Simple in-memory sensors for development and tests."""

from __future__ import annotations

import logging

from shared.base_sensor import BaseSensor, StateChangeCallback


logger = logging.getLogger(__name__)


class SimulatedBinarySensor(BaseSensor):
    """A manually toggled sensor useful for local development and tests."""

    sensor_type = "simulated"
    def __init__(self, sensor_id: str, initial_state: str = "clear") -> None:
        self.sensor_id = sensor_id
        self._state = initial_state
        self._callbacks: list[StateChangeCallback] = []

    def read(self) -> str:
        return self._state

    def on_change(self, callback: StateChangeCallback) -> None:
        self._callbacks.append(callback)

    def close(self) -> None:
        self._callbacks.clear()

    def set_state(self, new_state: str) -> None:
        previous_state = self._state
        self._state = new_state
        if previous_state != new_state:
            for callback in list(self._callbacks):
                try:
                    callback(new_state)
                except Exception:
                    logger.exception("Error in sensor state-change callback")
