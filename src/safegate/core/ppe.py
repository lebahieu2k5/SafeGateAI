"""Spatial PPE inference independent from a detector implementation."""

from __future__ import annotations

from dataclasses import dataclass

from .geometry import Box


@dataclass(frozen=True)
class Detection:
    label: str
    box: Box
    confidence: float = 1.0


PPE_REGION = {
    "hardhat": (0.00, 0.00, 1.00, 0.32),
    "safety-vest": (0.10, 0.18, 0.90, 0.68),
    "gloves": (0.00, 0.25, 1.00, 0.78),
    "safety-boots": (0.10, 0.72, 0.90, 1.00),
}


def relative_region(person: Box, ppe_type: str) -> Box:
    """Build an expected PPE region relative to a person box."""
    try:
        x1, y1, x2, y2 = PPE_REGION[ppe_type]
    except KeyError as exc:
        raise ValueError(f"Unsupported PPE type: {ppe_type}") from exc
    return Box(person.x1 + person.width * x1,
               person.y1 + person.height * y1,
               person.x1 + person.width * x2,
               person.y1 + person.height * y2)


def infer_ppe(person: Box, detections: list[Detection], required: list[str],
              overlap_threshold: float = 0.05,
              confidence_threshold: float = 0.25) -> dict[str, str]:
    """Return ``present``, ``missing`` or ``unknown`` for each required PPE.

    A missing label is only produced when the person box is sufficiently
    observable. The caller should use temporal voting before alerting.
    """
    result: dict[str, str] = {}
    for ppe_type in required:
        region = relative_region(person, ppe_type)
        if ppe_type == "hardhat":
            head = max(
                (d for d in detections if d.label == "head"
                 and d.confidence >= confidence_threshold
                 and d.box.area > 0
                 and d.box.intersection_over_area(region) >= overlap_threshold),
                key=lambda d: (d.box.intersection_over_area(region), d.confidence),
                default=None,
            )
            if head is None:
                result[ppe_type] = "unknown"
                continue
            region = head.box
        matches = [d for d in detections
                   if d.label == ppe_type
                   and d.confidence >= confidence_threshold
                   and region.intersection_over_area(d.box) >= overlap_threshold]
        result[ppe_type] = "present" if matches else "missing"
    return result
