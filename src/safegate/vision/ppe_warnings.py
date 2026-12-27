"""Per-person helmet and vest warnings shared by the preview modes."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace

from safegate.core.geometry import Box
from safegate.core.ppe import infer_ppe, relative_region
from safegate.core.voting import TemporalVoter
from safegate.vision.detector import FRAME_ID, PPE_LOG, PersonDetection
from safegate.vision.tracker import CentroidTracker

REQUIRED = ("hardhat", "safety-vest")
VIDEO_EVIDENCE_AGE = 3.


def warning_states(current: dict[str, str], voted: dict[str, str]) -> dict[str, str]:
    states = {}
    for kind in current:
        observation = current.get(kind, "unknown")
        stable = voted.get(kind, "unknown")
        conflicting_warning = observation == "present" and stable == "missing"
        states[kind] = "unknown" if observation == "unknown" or conflicting_warning else stable
    return states


@dataclass(frozen=True)
class PersonWarning:
    person: PersonDetection
    states: dict[str, str]
    regions: dict[str, Box] = field(default_factory=dict)
    track_id: int | None = field(default=None, repr=False)


def ppe_states(person: PersonDetection, *, pose: bool = False) -> dict[str, str]:
    if not pose:
        return infer_ppe(person.box, list(person.detections), list(REQUIRED))
    labels = {item.label for item in person.detections}
    anchors = dict(zip(REQUIRED, ("head", "visible-torso"), strict=True))
    for kind in ("gloves", "boots"):
        if "visible-" + kind in labels or kind in person.uncertain_ppe:
            anchors[kind] = "visible-" + kind
    return {kind: ("present" if kind in labels and kind not in person.uncertain_ppe else "missing"
                   if region in labels and kind not in person.uncertain_ppe else "unknown")
            for kind, region in anchors.items()}


def inspect_people(people: list[PersonDetection], *, pose: bool = False) -> list[PersonWarning]:
    return [PersonWarning(person, ppe_states(person, pose=pose), ppe_regions(person, pose=pose))
            for person in people]


def ppe_regions(person: PersonDetection, *, pose: bool) -> dict[str, Box]:
    regions = {}
    for kind, label in zip(REQUIRED, ("head", "visible-torso"), strict=True):
        expected = relative_region(person.box, kind)
        candidates = [item for item in person.detections if item.label == label
                      and item.box.area > 0 and item.confidence >= .25]
        if kind == "hardhat" and not pose:
            candidates = [item for item in candidates if item.box.intersection_over_area(expected) >= .05]
        if candidates:
            anchor = max(candidates, key=lambda item: (
                item.box.intersection_over_area(expected), item.confidence,
            )).box
            regions[kind] = anchor
        elif kind == "safety-vest" and not pose:
            regions[kind] = expected
    for kind in ("gloves", "boots"):
        boxes = [d.box for d in person.detections if d.label == "visible-" + kind and d.box.area > 0]
        if boxes:
            regions[kind] = Box(min(b.x1 for b in boxes), min(b.y1 for b in boxes),
                                max(b.x2 for b in boxes), max(b.y2 for b in boxes))
    return regions


class WarningTracker:
    def __init__(self, *, video_file: bool = False) -> None:
        self.tracker = CentroidTracker(max_distance=.15, max_missing=3)
        self.voter = TemporalVoter(max_age_seconds=VIDEO_EVIDENCE_AGE if video_file else None)
        self.last_time: float | None = None
        self.warnings: list[PersonWarning] = []

    def update(self, people: list[PersonWarning], timestamp: float) -> list[PersonWarning]:
        if self.last_time == timestamp:
            return self.warnings
        if self.last_time is not None and not 0 < timestamp - self.last_time <= 3:
            self.tracker = CentroidTracker(max_distance=.15, max_missing=3)
            self.voter = TemporalVoter(max_age_seconds=self.voter.max_age_seconds)
        old_ids = self.tracker.active_ids
        tracks = self.tracker.update([item.person for item in people])
        for track_id in old_ids - self.tracker.active_ids:
            self.voter.clear(track_id)
        self.last_time = timestamp
        self.warnings = [
            replace(item, states=warning_states(
                item.states, self.voter.update(track.track_id, item.states, timestamp=timestamp),
            ), track_id=track.track_id) for track, item in zip(tracks, people, strict=True)
        ]
        if PPE_LOG.isEnabledFor(logging.DEBUG):
            for current, stable in zip(people, self.warnings, strict=True):
                reason = {kind: ("unobserved_or_ambiguous" if current.states.get(kind, "unknown") == "unknown" else
                                 "pending_or_conflicting_votes" if value == "unknown" else
                                 "confirmed") for kind, value in stable.states.items()}
                PPE_LOG.debug("frame=%s track_id=%s observed=%s ppe_status=%s reason=%s",
                              FRAME_ID.get(), stable.track_id, current.states, stable.states, reason)
        return self.warnings
