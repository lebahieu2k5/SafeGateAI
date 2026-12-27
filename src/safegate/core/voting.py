"""Temporal voting for stable per-track PPE decisions."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from math import isfinite


@dataclass
class TemporalVoter:
    window_size: int = 15
    vote_ratio: float = 0.60
    min_observations: int = 5
    max_age_seconds: float | None = None
    _history: dict[int, deque[tuple[float, dict[str, str]]]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.window_size < 1 or not 0 < self.vote_ratio <= 1:
            raise ValueError("Invalid temporal voting configuration")
        if self.min_observations < 1 or self.min_observations > self.window_size:
            raise ValueError("min_observations must be within window_size")
        if self.max_age_seconds is not None and (not isfinite(self.max_age_seconds) or self.max_age_seconds <= 0):
            raise ValueError("max_age_seconds must be positive and finite")

    def update(self, track_id: int, states: dict[str, str], *, timestamp: float = 0.) -> dict[str, str]:
        history = self._history.setdefault(track_id, deque(maxlen=self.window_size))
        if self.max_age_seconds is not None:
            cutoff = timestamp - self.max_age_seconds
            while history and history[0][0] < cutoff:
                history.popleft()
        history.append((timestamp, dict(states)))
        return self.current(track_id)

    def current(self, track_id: int) -> dict[str, str]:
        history = self._history.get(track_id)
        if not history:
            return {}
        result: dict[str, str] = {}
        for ppe_type in history[-1][1]:
            values = [item.get(ppe_type) for _, item in history]
            missing = values.count("missing")
            present = values.count("present")
            observed = missing + present
            state = "unknown"
            if observed >= self.min_observations:
                if missing / observed >= self.vote_ratio:
                    state = "missing"
                elif present / observed >= self.vote_ratio:
                    state = "present"
            result[ppe_type] = state
        return result

    def clear(self, track_id: int) -> None:
        self._history.pop(track_id, None)
