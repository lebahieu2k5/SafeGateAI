"""Local alerts for the laptop demo."""

from __future__ import annotations

import logging
import threading
import time

from safegate.core.gate import GateEvent

LOGGER = logging.getLogger(__name__)


class LocalAlertManager:
    def __init__(self, cooldown_seconds: float = 30.0, sound: bool = True) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.sound = sound
        self._last_alert: dict[int, float] = {}

    def notify(self, event: GateEvent) -> bool:
        if not event.decision.should_alert:
            return False
        now = time.monotonic()
        if now - self._last_alert.get(event.track_id, -float("inf")) < self.cooldown_seconds:
            return False
        self._last_alert[event.track_id] = now
        message = f"CANH BAO: track {event.track_id}, thieu {', '.join(event.decision.missing)}"
        LOGGER.warning(message)
        if self.sound:
            threading.Thread(target=self._beep, daemon=True).start()
        return True

    def forget(self, track_id: int) -> None:
        self._last_alert.pop(track_id, None)

    @staticmethod
    def _beep() -> None:
        try:
            import winsound
            winsound.Beep(1000, 350)
        except (ImportError, RuntimeError):
            print("\a", end="", flush=True)
