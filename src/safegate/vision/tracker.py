"""Small CPU centroid tracker for the coursework demo.

It is intentionally an adapter boundary: ByteTrack can replace it later.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

from safegate.core.geometry import Point
from safegate.vision.detector import PersonDetection


@dataclass(frozen=True)
class Track:
    track_id: int
    detection: PersonDetection
    foot_point: Point


class CentroidTracker:
    def __init__(self, max_distance: float = 120.0, max_missing: int = 15) -> None:
        self.max_distance = max_distance
        self.max_missing = max_missing
        self._next_id = 1
        self._points: dict[int, Point] = {}
        self._missing: dict[int, int] = {}

    @property
    def active_ids(self) -> set[int]:
        """IDs retained for matching, including temporarily missing tracks."""
        return set(self._points)

    def update(self, detections: list[PersonDetection]) -> list[Track]:
        available = set(self._points)
        points = [detection.box.bottom_center for detection in detections]
        pairs = []
        for index, point in enumerate(points):
            for existing_id, previous in self._points.items():
                distance = hypot(point.x - previous.x, point.y - previous.y)
                if distance < self.max_distance:
                    pairs.append((distance, existing_id, index))
        matches: dict[int, int] = {}
        for _, candidate_id, index in sorted(pairs):
            if candidate_id in available and index not in matches:
                matches[index] = candidate_id
                available.remove(candidate_id)
        tracks: list[Track] = []
        for index, (detection, point) in enumerate(zip(detections, points, strict=True)):
            track_id = matches.get(index)
            if track_id is None:
                track_id = self._next_id
                self._next_id += 1
            self._points[track_id] = point
            self._missing[track_id] = 0
            tracks.append(Track(track_id, detection, point))
        for track_id in available:
            self._missing[track_id] = self._missing.get(track_id, 0) + 1
            if self._missing[track_id] > self.max_missing:
                self._points.pop(track_id, None)
                self._missing.pop(track_id, None)
        return tracks
