"""Optional relational gloves/boots assessment; hidden limbs stay unknown."""
from __future__ import annotations

from dataclasses import replace
from math import isfinite
from pathlib import Path
from typing import Any

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.vision.detector import PersonDetection, UltralyticsDetector


def limb_regions(person: Box, points: list[list[float]], width: int, height: int) -> list[Detection]:
    regions = []
    for kind, indices, radius in (("gloves", (9, 10), .09), ("boots", (15, 16), .12)):
        pair = []
        for index in indices:
            x, y, score = points[index]
            size = max(8., person.width * radius)
            box = Box(x - size, y - size, x + size, y + size)
            if (all(isfinite(v) for v in (x, y, score)) and score >= .75
                    and person.x1 <= x <= person.x2 and person.y1 <= y <= person.y2
                    and 2 < box.x1 < box.x2 < width - 2 and 2 < box.y1 < box.y2 < height - 2):
                pair.append(Detection("visible-" + kind, box, score))
        regions.extend(pair)
    return regions


class LimbPPE:
    confidence: float = .35
    def __init__(self, weights: Path) -> None:
        self.detector = UltralyticsDetector(weights, confidence=.25, image_size=512)
        if self.detector.names != {0: "boots", 1: "gloves"}:
            raise ValueError("Limb PPE model must use boots/gloves IDs 0/1")

    def predictions(self, frame: Any, people: list[PersonDetection]) -> tuple[list[Detection], list[PersonDetection]]:
        candidates = self.detector.detect(frame, confidence=.25, image_size=512)
        additions: list[list[Detection]] = [[] for _ in people]
        uncertain = [set(p.uncertain_ppe) for p in people]
        boxes = []
        for kind in ("gloves", "boots"):
            anchors = [(i, j, region.box) for i, person in enumerate(people)
                       for j, region in enumerate(person.detections) if region.label == "visible-" + kind]
            covered: set[tuple[int, int]] = set()
            for item in sorted(candidates, key=lambda d: d.confidence, reverse=True):
                if item.label != kind or item.box.area <= 0 or not all(isfinite(v) for v in (
                    item.confidence, item.box.x1, item.box.y1, item.box.x2, item.box.y2,
                )):
                    continue
                owners = [(i, j) for i, j, region in anchors
                          if max(region.intersection_over_area(item.box), item.box.intersection_over_area(region)) >= .3]
                if len({i for i, _ in owners}) != 1 or len(owners) != 1 or item.confidence < self.confidence:
                    for i, _ in owners:
                        uncertain[i].add(kind)
                    continue
                i, j = owners[0]
                if (i, j) in covered:
                    continue
                region = people[i].detections[j].box
                # Coverage of a tiny anchor alone is insufficient: a torso-size box
                # can cover the wrist while not actually describing a glove/boot.
                if item.box.intersection_over_area(region) < .3 or item.box.area > 4 * region.area:
                    uncertain[i].add(kind)
                    continue
                covered.add((i, j))
                boxes.append(item)
            for i, person in enumerate(people):
                own = [(j, region) for owner, j, region in anchors if owner == i]
                # A pose landmark estimates visibility, not glove/boot safety certification.
                obscured = any(region.intersection_over_area(other.box) >= .3
                               for _, region in own for k, other in enumerate(people) if k != i)
                partial_limb = len(own) == 1
                if len(own) not in (1, 2) or obscured:
                    uncertain[i].add(kind)
                elif all((i, j) in covered for j, _ in own):
                    if partial_limb:
                        # One equipped limb says nothing about the unseen side; never claim full compliance.
                        uncertain[i].add(kind)
                    elif kind not in uncertain[i]:
                        additions[i].append(Detection(kind, person.box, 1.))
        return boxes, [replace(p, detections=(*p.detections, *extra), uncertain_ppe=frozenset(weak))
                       for p, extra, weak in zip(people, additions, uncertain, strict=True)]