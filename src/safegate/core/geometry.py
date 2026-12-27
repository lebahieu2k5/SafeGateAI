"""Geometry primitives used by gate and PPE reasoning."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True)
class Box:
    """Axis-aligned bounding box using image coordinates."""

    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        if self.x2 < self.x1 or self.y2 < self.y1:
            raise ValueError("Box coordinates must satisfy x2>=x1 and y2>=y1")

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def bottom_center(self) -> Point:
        return Point((self.x1 + self.x2) / 2, self.y2)

    @property
    def area(self) -> float:
        return self.width * self.height

    def intersection_over_area(self, other: Box) -> float:
        """Return intersection area divided by this box area."""
        if self.area == 0:
            return 0.0
        ix1 = max(self.x1, other.x1)
        iy1 = max(self.y1, other.y1)
        ix2 = min(self.x2, other.x2)
        iy2 = min(self.y2, other.y2)
        area = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
        return area / self.area


def signed_side(line_start: Point, line_end: Point, point: Point) -> float:
    """Cross product sign: positive/negative side of an oriented line."""
    return ((line_end.x - line_start.x) * (point.y - line_start.y)
            - (line_end.y - line_start.y) * (point.x - line_start.x))


def crossed_line(previous: Point, current: Point, line_start: Point,
                 line_end: Point, dead_band: float = 0.0) -> bool:
    """Return true when movement crosses the finite line segment."""
    line_length = ((line_end.x - line_start.x) ** 2
                   + (line_end.y - line_start.y) ** 2) ** 0.5
    if line_length == 0:
        raise ValueError("Gate line must have non-zero length")
    before = signed_side(line_start, line_end, previous) / line_length
    after = signed_side(line_start, line_end, current) / line_length
    if abs(before) <= dead_band or abs(after) <= dead_band:
        return False
    if not ((before < 0 < after) or (after < 0 < before)):
        return False
    dx = current.x - previous.x
    dy = current.y - previous.y
    line_dx = line_end.x - line_start.x
    line_dy = line_end.y - line_start.y
    denominator = dx * line_dy - dy * line_dx
    if denominator == 0:
        return False
    movement_t = ((line_start.x - previous.x) * line_dy
                  - (line_start.y - previous.y) * line_dx) / denominator
    segment_u = ((line_start.x - previous.x) * dy
                 - (line_start.y - previous.y) * dx) / denominator
    return 0 <= movement_t <= 1 and 0 <= segment_u <= 1


def direction(previous: Point, current: Point, line_start: Point,
              line_end: Point) -> str:
    """Return entering/exiting based on the configured line orientation."""
    before = signed_side(line_start, line_end, previous)
    after = signed_side(line_start, line_end, current)
    if before == after or before == 0 or after == 0:
        return "unknown"
    return "entering" if before < after else "exiting"
