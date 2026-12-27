"""Gate crossing state machine for the single-camera coursework demo."""

from __future__ import annotations

from dataclasses import dataclass, field
from math import hypot

from .geometry import Point, crossed_line, direction, signed_side
from .rules import RuleDecision, evaluate_rule
from .voting import TemporalVoter


@dataclass
class TrackState:
    track_id: int
    previous_point: Point | None = None
    crossed: bool = False
    alerted: bool = False


@dataclass(frozen=True)
class GateEvent:
    track_id: int
    direction: str
    decision: RuleDecision


@dataclass
class GateEngine:
    line_start: Point
    line_end: Point
    required_ppe: list[str]
    allowed_direction: str = "entering"
    dead_band: float = 0.0
    voter: TemporalVoter = field(default_factory=TemporalVoter)
    tracks: dict[int, TrackState] = field(default_factory=dict)

    def update(self, track_id: int, foot_point: Point,
               frame_states: dict[str, str]) -> GateEvent | None:
        track = self.tracks.setdefault(track_id, TrackState(track_id))
        voted_states = self.voter.update(track_id, frame_states)
        event: GateEvent | None = None
        line_length = hypot(self.line_end.x - self.line_start.x,
                            self.line_end.y - self.line_start.y)
        if line_length == 0:
            raise ValueError("Gate line must have non-zero length")
        # Keep the last point outside the band so intermediate frames do not
        # erase the side the person approached from.
        side = signed_side(self.line_start, self.line_end, foot_point)
        if abs(side) <= self.dead_band * line_length:
            return None
        if (track.previous_point is not None and not track.crossed
                and crossed_line(track.previous_point, foot_point, self.line_start,
                                 self.line_end, self.dead_band)):
            movement = direction(track.previous_point, foot_point,
                                 self.line_start, self.line_end)
            if movement == self.allowed_direction:
                track.crossed = True
                if not track.alerted:
                    crossing_states = {kind: state if frame_states.get(kind) == state else "unknown"
                                       for kind, state in voted_states.items()}
                    decision = evaluate_rule(self.required_ppe, crossing_states)
                    event = GateEvent(track_id, movement, decision)
                    if decision.should_alert:
                        track.alerted = True
        track.previous_point = foot_point
        return event

    def forget(self, track_id: int) -> None:
        self.tracks.pop(track_id, None)
        self.voter.clear(track_id)
