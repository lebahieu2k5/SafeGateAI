"""Use pose landmarks to assess who is wearing detected helmets and vests."""
from __future__ import annotations

import json
from concurrent.futures import Executor, wait
from contextvars import copy_context
from math import hypot
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from safegate.vision.limb_ppe import LimbPPE

from safegate.core.geometry import Box
from safegate.core.ppe import Detection, relative_region
from safegate.pipeline.cloud_artifacts import FOUR_CLASS_PPE_NAMES, digest
from safegate.vision.detector import PersonDetection, UltralyticsDetector

PPE_LABELS = {"helmet": "hardhat", "safety_vest": "safety-vest",
              "hardhat": "hardhat", "safety-vest": "safety-vest"}
EXPLICIT_PPE = {"helmet": "hardhat", "no_helmet": "hardhat", "vest": "safety-vest", "no_vest": "safety-vest"}
POSE_ANCHORS = {"hardhat": "head", "safety-vest": "visible-torso"}
MIN_CANDIDATE = .05
MIN_ANCHORED = .25
MIN_UNASSIGNED = .35
STREAM_HELMET_DIRECT = .70
STREAM_HELMET_CROP = .50
RECHECK_SIZE = 320
DETAIL_SIZE = 768
CROP_SIZE = 256
CROP_LIMIT = 2
TIGHT_CROP_SIZE = 192
MIN_VISIBLE_WIDTH = 16
POSE_CROP_LIMIT = 6


def checked_model(root: Path, record_name: str, filename: str) -> Path:
    record = json.loads((root / "configs" / record_name).read_text(encoding="utf-8"))
    weights = root / filename
    if (record["file"] != filename or weights.resolve() != weights
            or weights.stat().st_size != record["bytes"]):
        raise ValueError("Tệp model không khớp hồ sơ cục bộ.")
    if digest(weights) != record["sha256"]:
        raise ValueError("SHA-256 model không khớp hồ sơ cục bộ.")
    return weights


def visible(points: list[list[float]], index: int) -> bool:
    x, y, conf = points[index]
    return conf >= .5 and x > 0 and y > 0


def pose_regions(person: Box, points: list[list[float]], width: int, height: int,
                 *, camera: bool = False) -> list[Detection]:
    result = []
    if visible(points, 5) and visible(points, 6):
        left, right = points[5], points[6]
        span = hypot(right[0] - left[0], right[1] - left[1])
        mid_x, mid_y = (left[0] + right[0]) / 2, (left[1] + right[1]) / 2
        half_width = min(.4 * span, .36 * person.width)
        has_hips = visible(points, 11) and visible(points, 12)
        minimum_depth = (.32 if camera and not has_hips else .55) * span
        depth = minimum_depth
        if has_hips:
            hip_y = (points[11][1] + points[12][1]) / 2
            depth = max(depth, min(.82 * (hip_y - mid_y), .95 * span))
        if (span >= 12 and person.x1 < mid_x < person.x2 and person.y1 <= mid_y
                and mid_y + minimum_depth < min(height, person.y2)
                and .25 * span < mid_x < width - .25 * span):
            result.append(Detection("visible-torso", Box(
                max(person.x1, mid_x - half_width), mid_y,
                min(person.x2, mid_x + half_width), min(person.y2, height, mid_y + depth),
            ), 1))
    face = [points[i] for i in range(5) if visible(points, i)]
    if len(face) >= 2:
        xs, ys = [p[0] for p in face], [p[1] for p in face]
        radius = max(5., (max(xs) - min(xs)) * .7)
        center = sum(xs) / len(xs)
        top, bottom = min(ys) - 1.25 * radius, max(ys) + .4 * radius
        visible_top = top >= 0 or (camera and len(face) >= 3 and person.y1 >= 2 and top >= -.25 * radius)
        if visible_top and bottom < height and radius < center < width - radius:
            result.append(Detection("head", Box(center - radius, max(0., top), center + radius, bottom), 1))
    return result


def anchor_score(item: Detection, person: PersonDetection, *, camera_head: bool = False) -> float:
    for region in person.detections:
        if region.label != POSE_ANCHORS[item.label]:
            continue
        if camera_head and region.box.y1 == 0 and item.box.y1 < 1:
            return 0.
        overlap = region.box.intersection_over_area(item.box)
        if item.confidence < MIN_ANCHORED:
            # Weak detections need substantial coverage and horizontal alignment.
            center = region.box.bottom_center.x
            if overlap < .4 or not item.box.x1 <= center <= item.box.x2:
                return 0.
        if camera_head and region.label == "head":
            center = item.box.bottom_center.x
            if (region.box.x1 <= center <= region.box.x2
                    and (item.box.y1 + item.box.y2) <= (region.box.y1 + region.box.y2)
                    and .35 * region.box.width <= item.box.width <= 1.6 * region.box.width):
                coverage = item.box.intersection_over_area(region.box)
                if coverage >= .65:
                    return max(overlap, coverage)
        return overlap
    return 0.


def covered_torsos(item: Detection, people: list[PersonDetection]) -> list[int]:
    if item.label != "safety-vest":
        return []
    return [index for index, person in enumerate(people) if anchor_score(item, person) >= .6]


def unique_pose_people(people: list[PersonDetection]) -> list[PersonDetection]:
    kept: list[PersonDetection] = []
    for person in sorted(people, key=lambda item: item.confidence, reverse=True):
        if any(
            min(person.box.intersection_over_area(prior.box), prior.box.intersection_over_area(person.box)) >= .65
            and any(a.label == b.label == "head"
                    and min(a.box.intersection_over_area(b.box), b.box.intersection_over_area(a.box)) >= .65
                    for a in person.detections for b in prior.detections)
            for prior in kept
        ):
            continue
        kept.append(person)
    return kept


class CombinedPPE:
    positive_confidence: float = .35
    negative_confidence: float = .50
    ppe_executor: Executor | None = None
    limb_ppe: LimbPPE | None = None

    def __init__(self, ppe: Path, pose: Path, *, ppe_executor: Executor | None = None) -> None:
        import torch
        from ultralytics import YOLO

        torch.set_num_threads(2)
        self.detector = UltralyticsDetector(ppe, image_size=416)
        self.pose = YOLO(str(pose))
        self.ppe_executor = ppe_executor

    @property
    def confidence(self) -> float:
        return self.detector.confidence

    @confidence.setter
    def confidence(self, value: float) -> None:
        self.detector.confidence = value

    def equipment(self, frame: Any, confidence: float, image_size: int) -> list[Detection]:
        return [Detection(PPE_LABELS[item.label], item.box, item.confidence)
                for item in self.detector.detect(frame, confidence=confidence, image_size=image_size)
                if item.label in PPE_LABELS and item.box.area > 0]

    def predictions(self, frame: Any, *, still: bool = False,
                    detailed: bool = False, camera: bool = False) -> tuple[list[Detection], list[PersonDetection]]:
        if set(getattr(self.detector, "names", {}).values()) == set(FOUR_CLASS_PPE_NAMES):
            return self.explicit_predictions(frame, still=still, detailed=detailed, camera=camera)
        candidates = self.equipment(frame, MIN_CANDIDATE, 416)
        threshold = max(self.confidence, MIN_UNASSIGNED)
        fixed_stream = not still and getattr(self.detector, "fixed_input_size", None) is not None
        detail_image = still and detailed
        people = (unique_pose_people(self.pose_observations(frame, image_size=DETAIL_SIZE))
                  if detail_image else self.pose_observations(frame))
        confirmed_torsos = self.recover_torsos(frame, candidates, people) if detail_image else set()
        assigned: list[dict[str, Detection]] = [{} for _ in people]
        uncertain: list[set[str]] = [set() for _ in people]
        recheck: list[Detection] | None = None
        boxes = []
        overlapping_vests: set[int] = set()
        for item in sorted(candidates, key=lambda item: item.confidence, reverse=True):
            covered = covered_torsos(item, people)
            if len(covered) > 1:
                overlapping_vests.update(covered)
                continue
            owners = [(anchor_score(item, person), index) for index, person in enumerate(people)]
            score, owner = max(owners, default=(0., -1), key=lambda pair: pair[0])
            verify_helmet = fixed_stream and item.label == "hardhat" and item.confidence < STREAM_HELMET_DIRECT
            if score < .10:
                if item.confidence >= threshold and not verify_helmet:
                    boxes.append(item)
                continue
            if item.label in assigned[owner]:
                continue
            if verify_helmet or item.confidence < MIN_ANCHORED:
                if verify_helmet:
                    # A different image-size request still uses the fixed ONNX input size.
                    observations = self.crop_equipment(
                        frame, item.box, (.45, .45, .50, 1.1), STREAM_HELMET_CROP, CROP_SIZE,
                    )
                else:
                    if recheck is None:
                        recheck = self.equipment(frame, .18, RECHECK_SIZE)
                    observations = recheck
                corroborated = max((other for other in observations if other.label == item.label
                                    and item.box.intersection_over_area(other.box) >= .6
                                    and other.box.intersection_over_area(item.box) >= .6),
                                   key=lambda other: other.confidence, default=None)
                if corroborated is None:
                    uncertain[owner].add(item.label)
                    continue
                item = corroborated
            boxes.append(item)
            assigned[owner][item.label] = item
        if overlapping_vests - {i for i, items in enumerate(assigned) if "safety-vest" in items}:
            for item in self.equipment(frame, MIN_ANCHORED, DETAIL_SIZE):
                covered = covered_torsos(item, people)
                if len(covered) == 1 and covered[0] in overlapping_vests:
                    owner = covered[0]
                    if item.label not in assigned[owner]:
                        boxes.append(item)
                        assigned[owner][item.label] = item
            for index in overlapping_vests:
                uncertain[index].add("safety-vest")
        self.recover_small_people(frame, people, assigned, uncertain, boxes,
                                  limit=4 if detail_image else CROP_LIMIT, confirmed_torsos=confirmed_torsos,
                                  min_helmet_score=STREAM_HELMET_CROP if fixed_stream else 0.)
        if (still and (detail_image or not any(item.label == "safety-vest" for item in boxes))
                and any("safety-vest" not in items
                        and any(region.label == POSE_ANCHORS["safety-vest"] and region.box.area > 0
                                for region in person.detections)
                        for person, items in zip(people, assigned, strict=True))):
            first: list[tuple[Detection, int | None]] = []
            for item in self.equipment(frame, .12, 640):
                torso_owners = covered_torsos(item, people)
                if len(torso_owners) == 1 and item.label not in assigned[torso_owners[0]]:
                    first.append((item, torso_owners[0]))
                    if detail_image:
                        uncertain[torso_owners[0]].add(item.label)
                elif torso_owners and not detail_image:
                    first.append((item, None))
            if first:
                for item in self.equipment(frame, .12, DETAIL_SIZE):
                    torso_owners = covered_torsos(item, people)
                    if len(torso_owners) != 1 or item.label in assigned[torso_owners[0]]:
                        continue
                    if any((owner is None or owner == torso_owners[0])
                           and prior.box.intersection_over_area(item.box) >= .65
                           and item.box.intersection_over_area(prior.box) >= .65 for prior, owner in first):
                        assigned[torso_owners[0]][item.label] = item
                        boxes.append(item)
        return boxes, [
            PersonDetection(person.box, person.confidence, (*person.detections, *items.values()),
                            frozenset(weak - items.keys()))
            for person, items, weak in zip(people, assigned, uncertain, strict=True)
        ]

    def explicit_predictions(self, frame: Any, *, still: bool,
                             detailed: bool, camera: bool) -> tuple[list[Detection], list[PersonDetection]]:
        size = (DETAIL_SIZE if detailed else 640) if still else 416
        if not still and not camera and self.ppe_executor and self.detector.fixed_input_size is not None:
            detection = self.ppe_executor.submit(copy_context().run, self.detector.detect,
                                                 frame, confidence=min(.35, self.positive_confidence, self.negative_confidence), image_size=size)
            try:
                people = self.pose_observations(frame)
            finally:
                # An error in Pose must not release a request that still owns the PPE predictor.
                wait((detection,))
            candidates = detection.result()
        else:
            if still and detailed:
                people = unique_pose_people(self.pose_observations(frame, image_size=size))
            elif camera:
                people = self.pose_observations(frame, camera=True)
            else:
                people = self.pose_observations(frame)
            candidates = self.detector.detect(frame, confidence=min(.25 if camera else .35,
                                               self.positive_confidence, self.negative_confidence), image_size=size)
        evidence: list[dict[str, dict[bool, Detection]]] = [{} for _ in people]
        ambiguous_worn: list[set[str]] = [set() for _ in people]
        boxes = []
        negatives = [item for item in candidates if item.label in {"no_helmet", "no_vest"}
                      and item.confidence >= self.negative_confidence]
        for candidate in sorted(candidates, key=lambda item: item.confidence, reverse=True):
            kind = EXPLICIT_PPE.get(candidate.label)
            if kind is None or candidate.box.area <= 0:
                continue
            negative = candidate.label.startswith("no_")
            if candidate.confidence < (self.negative_confidence if negative else self.positive_confidence):
                continue
            item = Detection(kind, candidate.box, candidate.confidence)
            camera_head = camera and candidate.label == "no_helmet"
            owners = [index for index, person in enumerate(people)
                      if anchor_score(item, person, camera_head=camera_head) >= .45]
            if len(owners) == 1:
                evidence[owners[0]].setdefault(kind, {}).setdefault(negative, item)
            elif owners and not negative:
                for index in owners:
                    ambiguous_worn[index].add(kind)
            elif not owners and not negative:
                threshold = max(self.confidence, MIN_UNASSIGNED,
                                STREAM_HELMET_DIRECT if not still and kind == "hardhat" else 0.)
                if item.confidence >= threshold and not any(
                    EXPLICIT_PPE[negative_item.label] == kind
                    and item.box.intersection_over_area(negative_item.box) >= .5
                    for negative_item in negatives
                ):
                    boxes.append(item)

        if camera:
            self.verify_camera_regions(frame, people, evidence, candidates)

        observed_people = []
        for person, observed, ambiguous in zip(people, evidence, ambiguous_worn, strict=True):
            positives = [items[False] for items in observed.values() if items.keys() == {False}]
            missing = {kind for kind, items in observed.items() if items.keys() == {True}} - ambiguous
            unknown = POSE_ANCHORS.keys() - missing - {item.label for item in positives}
            boxes.extend(positives)
            observed_people.append(PersonDetection(person.box, person.confidence, (*person.detections, *positives),
                                                   frozenset(unknown)))
        return boxes, observed_people

    def verify_camera_regions(self, frame: Any, people: list[PersonDetection],
                           evidence: list[dict[str, dict[bool, Detection]]],
                           candidates: list[Detection]) -> None:
        height, width = frame.shape[:2]
        # Spend at most one extra inference on the clearest visible region.
        targets = []
        for kind, anchor in POSE_ANCHORS.items():
            for owner, person in enumerate(people):
                if kind in evidence[owner]:
                    continue
                for region in person.detections:
                    box = region.box
                    if region.label != anchor or min(box.width, box.height) < 20:
                        continue
                    if not (0 < box.x1 < box.x2 < width and 0 <= box.y1 < box.y2 < height):
                        continue
                    if any(index != owner and box.intersection_over_area(other.box) >= .35
                           for index, neighbor in enumerate(people)
                           for other in neighbor.detections if other.label == anchor):
                        continue
                    targets.append((kind, owner, box))
        if not targets:
            return
        kind, owner, primary = max(targets, key=lambda target: (target[0] == "hardhat", target[2].area))
        regions = {kind: primary}
        if kind == "hardhat" and primary.width >= .18 * width:
            regions.update((label, box) for label, index, box in targets if index == owner and label != kind)
        x1 = max(0, min(round(box.x1 - (.55 if label == "hardhat" else .32) * box.width)
                        for label, box in regions.items()))
        x2 = min(width, max(round(box.x2 + (.55 if label == "hardhat" else .32) * box.width)
                           for label, box in regions.items()))
        y1 = max(0, min(round(box.y1 - (.65 if label == "hardhat" else .36) * box.height)
                        for label, box in regions.items()))
        y2 = min(height, max(round(box.y2 + .40 * box.height) for box in regions.values()))
        observations: dict[str, dict[bool, Detection]] = {kind: {} for kind in regions}
        possible_worn = {kind for kind, box in regions.items() if any(
            not item.label.startswith("no_") and EXPLICIT_PPE.get(item.label) == kind
            and box.intersection_over_area(item.box) >= .20 for item in candidates
        )}
        for found in self.detector.detect(frame[y1:y2, x1:x2], confidence=.25, image_size=416):
            label = EXPLICIT_PPE.get(found.label)
            if label is None or label not in regions:
                continue
            item = Detection(label, Box(found.box.x1 + x1, found.box.y1 + y1,
                                        found.box.x2 + x1, found.box.y2 + y1), found.confidence)
            camera_head = found.label == "no_helmet"
            overlap = anchor_score(item, people[owner], camera_head=camera_head)
            negative = found.label.startswith("no_")
            if not negative and overlap >= .20:
                possible_worn.add(label)
            cutoff = (max(.25, self.negative_confidence - .05) if label == "hardhat" else self.negative_confidence
                      ) if negative else max(.50, self.positive_confidence)
            if overlap >= .45 and item.confidence >= cutoff:
                if any(index != owner and anchor_score(item, person, camera_head=camera_head) >= .45
                       for index, person in enumerate(people)):
                    if not negative:
                        possible_worn.add(label)
                    continue
                prior = observations[label].get(negative)
                if prior is None or item.confidence > prior.confidence:
                    observations[label][negative] = item
        for label, items in observations.items():
            if (items.keys() == {True} and label not in possible_worn) or items.keys() == {False}:
                evidence[owner][label] = items

    def recover_torsos(self, frame: Any, candidates: list[Detection], people: list[PersonDetection]) -> set[int]:
        height, width = frame.shape[:2]
        confirmed = set()
        helmets = [item for item in candidates if item.label == "hardhat" and item.confidence >= .18
                   and item.box.width <= .08 * width]
        for helmet in sorted(helmets, key=lambda item: item.confidence, reverse=True)[:POSE_CROP_LIMIT]:
            box = helmet.box
            owners = [index for index, person in enumerate(people)
                      if box.intersection_over_area(relative_region(person.box, "hardhat")) >= .5]
            if any(region.label == "visible-torso" and region.box.width >= MIN_VISIBLE_WIDTH
                   for index in owners for region in people[index].detections):
                continue
            center = (box.x1 + box.x2) / 2
            left = max(0, round(center - 3 * box.width))
            right = min(width, round(center + 3 * box.width))
            top = max(0, round(box.y1 - box.height))
            bottom = min(height, round(box.y2 + 8 * box.height))
            if right <= left or bottom <= top:
                continue

            def translate(local: Box, x: int = left, y: int = top) -> Box:
                return Box(local.x1 + x, local.y1 + y, local.x2 + x, local.y2 + y)

            crop = frame[top:bottom, left:right]
            viable = []
            for person in self.pose_observations(crop, image_size=DETAIL_SIZE):
                person_box = translate(person.box)
                if box.intersection_over_area(relative_region(person_box, "hardhat")) < .5:
                    continue
                regions = tuple(
                    Detection(region.label, translate(region.box), region.confidence)
                    for region in person.detections
                    if 2 <= region.box.x1 < region.box.x2 <= right - left - 2
                    and 2 <= region.box.y1 < region.box.y2 <= bottom - top - 2
                )
                if any(region.label == "visible-torso" for region in regions):
                    viable.append(PersonDetection(person_box, person.confidence, regions))
            viable = unique_pose_people(viable)
            if len(viable) != 1 or len(owners) > 1:
                continue
            recovered = viable[0]
            if owners:
                original = people[owners[0]]
                for first in original.detections:
                    if first.label == "visible-torso" and first.box.width >= 10 and any(
                        second.label == first.label and second.box.width >= 10
                        and min(first.box.intersection_over_area(second.box),
                                second.box.intersection_over_area(first.box)) >= .5
                        for second in recovered.detections
                    ):
                        confirmed.add(owners[0])
                labels = {region.label for region in original.detections}
                additions = tuple(region for region in recovered.detections if region.label not in labels)
                people[owners[0]] = PersonDetection(original.box, original.confidence, original.detections + additions)
            elif not any(recovered.box.intersection_over_area(person.box) >= .5
                         and person.box.intersection_over_area(recovered.box) >= .5 for person in people):
                people.append(recovered)
        return confirmed

    def recover_small_people(self, frame: Any, people: list[PersonDetection],
                             assigned: list[dict[str, Detection]], uncertain: list[set[str]],
                             boxes: list[Detection], *, limit: int, confirmed_torsos: set[int],
                             min_helmet_score: float) -> None:
        def accept(index: int, items: list[Detection]) -> None:
            for item in items:
                if item.label in assigned[index]:
                    continue
                score = anchor_score(item, people[index])
                if score < .45 or any(anchor_score(item, other) >= score
                                      for owner, other in enumerate(people) if owner != index):
                    continue
                if item.label == "hardhat" and item.confidence < min_helmet_score:
                    uncertain[index].add(item.label)
                    continue
                if any(item.label == prior.label and prior.box.intersection_over_area(item.box) >= .7
                       and item.box.intersection_over_area(prior.box) >= .7 for prior in boxes):
                    continue
                boxes.append(item)
                assigned[index][item.label] = item

        width = frame.shape[1]
        small = [index for index, person in enumerate(people) if person.box.width <= .18 * width
                 and any(kind not in assigned[index] and region.label == anchor
                         for region in person.detections
                         for kind, anchor in POSE_ANCHORS.items())]
        small.sort(key=lambda index: people[index].confidence, reverse=True)
        for index in small[:limit]:
            person = people[index]
            accept(index, self.crop_equipment(frame, person.box, (.20, .25, .20, -.05), .30, CROP_SIZE))
            visible = {kind: region.box for kind, label in POSE_ANCHORS.items()
                       for region in person.detections if region.label == label}
            unresolved = visible.keys() - assigned[index].keys()
            if not unresolved:
                continue
            tight = (.25, .25, .08, .05)
            first = self.crop_equipment(frame, person.box, tight, .18, TIGHT_CROP_SIZE)
            if any(item.label in unresolved for item in first):
                second = self.crop_equipment(frame, person.box, tight, .10, CROP_SIZE)
                # Use the tighter box when two scales agree on the position of the equipment.
                matches = (
                    min((a, b), key=lambda item: item.box.area)
                    for a in first for b in second if a.label == b.label
                    and min(a.box.intersection_over_area(b.box), b.box.intersection_over_area(a.box)) >= .2
                    and max(a.box.intersection_over_area(b.box), b.box.intersection_over_area(a.box)) >= .7
                )
                accept(index, sorted(matches, key=lambda item: item.box.area))
            for kind, region in visible.items():
                if kind in assigned[index]:
                    continue
                confirmed_torso = kind == "safety-vest" and index in confirmed_torsos
                if (region.width < MIN_VISIBLE_WIDTH and not confirmed_torso) or any(
                    item.label == kind and anchor_score(item, person) >= .45 for item in first
                ):
                    uncertain[index].add(kind)

    def crop_equipment(self, frame: Any, box: Box, margins: tuple[float, float, float, float],
                       confidence: float, size: int) -> list[Detection]:
        height, width = frame.shape[:2]
        left, right, top, bottom = margins
        x1 = max(0, round(box.x1 - left * box.width))
        x2 = min(width, round(box.x2 + right * box.width))
        y1 = max(0, round(box.y1 - top * box.height))
        y2 = min(height, round(box.y2 + bottom * box.height))
        if x2 <= x1 or y2 <= y1:
            return []
        return [Detection(found.label, Box(found.box.x1 + x1, found.box.y1 + y1,
                                            found.box.x2 + x1, found.box.y2 + y1), found.confidence)
                for found in self.equipment(frame[y1:y2, x1:x2], confidence, size)]

    def pose_observations(self, frame: Any, *, image_size: int = 416,
                          camera: bool = False) -> list[PersonDetection]:
        results = self.pose.predict(frame, imgsz=image_size, conf=.4, device="cpu", verbose=False)
        if not results:
            return []
        pose = results[0]
        if pose.boxes is None or pose.keypoints is None:
            return []
        height, width = frame.shape[:2]
        observations = []
        for coords, conf, points in zip(pose.boxes.xyxy.tolist(), pose.boxes.conf.tolist(),
                                        pose.keypoints.data.tolist(), strict=True):
            box = Box(*coords)
            regions = pose_regions(box, points, width, height, camera=camera)
            if getattr(self, "limb_ppe", None) is not None:
                from safegate.vision.limb_ppe import limb_regions

                regions.extend(limb_regions(box, points, width, height))
            observations.append(PersonDetection(box, conf, tuple(regions)))
        return observations

    def predict(self, frame: Any) -> list[PersonDetection]:
        return self.predictions(frame)[1]
