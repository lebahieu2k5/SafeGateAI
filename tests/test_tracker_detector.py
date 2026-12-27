import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from safegate.core.geometry import Box
from safegate.core.ppe import infer_ppe
from safegate.vision.detector import NullDetector, PersonDetection, UltralyticsDetector
from safegate.vision.tracker import CentroidTracker


def person(x: float) -> PersonDetection:
    box = Box(x, 0, x + 50, 100)
    return PersonDetection(box, 0.9, ())


def test_null_detector_is_safe_without_model() -> None:
    assert NullDetector().predict(object()) == []


def test_centroid_tracker_reuses_id_and_expires_missing_track() -> None:
    tracker = CentroidTracker(max_distance=100, max_missing=1)
    first = tracker.update([person(10)])
    second = tracker.update([person(20)])
    assert first[0].track_id == second[0].track_id
    assert tracker.update([]) == []
    assert tracker.update([]) == []
    new_track = tracker.update([person(20)])
    assert new_track[0].track_id != first[0].track_id


@pytest.mark.parametrize("reverse", [False, True])
def test_tracker_reserves_the_closest_match_regardless_of_detection_order(reverse) -> None:
    tracker = CentroidTracker(max_distance=60)
    left, right = tracker.update([person(0), person(40)])
    detections = [person(21), person(42)]
    if reverse:
        detections.reverse()
    assert {t.detection.box.x1: t.track_id for t in tracker.update(detections)} == {
        21: left.track_id, 42: right.track_id,
    }


def test_yolo_assigns_one_helmet_to_only_one_overlapping_person(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    boxes = SimpleNamespace(
        xyxy=np.array([(0, 0, 100, 200), (45, 0, 145, 200), (30, 10, 70, 45),
                       (65, 10, 105, 45), (55, 0, 80, 35)]),
        cls=np.array([0, 0, 1, 1, 2]), conf=np.ones(5),
    )
    model = SimpleNamespace(names={0: "person", 1: "head", 2: "hardhat"},
                            predict=lambda *args, **kwargs: [SimpleNamespace(boxes=boxes)])
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda *args: model))
    weights = tmp_path / "stub.pt"
    weights.touch()
    detector = UltralyticsDetector(weights)
    people = detector.predict(np.zeros((360, 640, 3), dtype=np.uint8))

    assert len(people) == 2
    assert [infer_ppe(item.box, list(item.detections), ["hardhat"]) for item in people] == [
        {"hardhat": "present"}, {"hardhat": "missing"},
    ]


def test_yolo_handles_a_result_without_boxes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    model = SimpleNamespace(names={0: "person"},
                            predict=lambda *args, **kwargs: [SimpleNamespace(boxes=None)])
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda *args: model))
    weights = tmp_path / "stub.pt"
    weights.touch()
    assert UltralyticsDetector(weights).predict(np.zeros((32, 48, 3), dtype=np.uint8)) == []
