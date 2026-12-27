import sys
from types import SimpleNamespace

import numpy as np
import pytest

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.vision.combined_ppe import CombinedPPE
from safegate.vision.detector import PersonDetection, UltralyticsDetector
from safegate.vision.ppe_warnings import ppe_states


def test_onnx_crop_uses_input_large_enough_for_end_to_end_topk(tmp_path, monkeypatch):
    options = []
    model = SimpleNamespace(names={0: "hardhat"}, predict=lambda _frame, **kwargs: options.append(kwargs) or [])
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda _: model))
    weights = tmp_path / "best.onnx"
    weights.touch()
    monkeypatch.setattr(UltralyticsDetector, "_onnx_input_size", staticmethod(lambda _: None), raising=False)
    detector = UltralyticsDetector(weights)
    detector.detect(None, image_size=192)
    assert options[0]["imgsz"] == 320
    assert options[0]["rect"] is False


def test_static_onnx_preserves_export_size_on_every_scan(tmp_path, monkeypatch):
    options = []
    model = SimpleNamespace(names={0: "hardhat"}, predict=lambda _frame, **kwargs: options.append(kwargs) or [])
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda _: model))
    monkeypatch.setattr(UltralyticsDetector, "_onnx_input_size", staticmethod(lambda _: (640, 640)), raising=False)
    weights = tmp_path / "best.onnx"
    weights.touch()
    detector = UltralyticsDetector(weights)
    for size in (416, 192, 768):
        detector.detect(None, image_size=size)
    assert [option["imgsz"] for option in options] == [(640, 640)] * 3


@pytest.mark.parametrize(("score", "crop_score", "expected"), [
    (.19, .40, "unknown"), (.59, 0., "unknown"), (.44, .61, "present"), (.89, 0., "present"),
])
def test_video_helmet_in_fixed_onnx_needs_reliable_evidence(score, crop_score, expected):
    frame = np.zeros((300, 220, 3), dtype=np.uint8)
    helmet = Detection("hardhat", Box(80, 35, 120, 67), score)
    person = PersonDetection(Box(48, 35, 158, 290), .9, (
        Detection("head", Box(87, 50, 113, 72)),
    ))
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, fixed_input_size=(640, 640))
    combined.pose_observations = lambda _: [person]
    combined.equipment = lambda *args: [helmet]
    combined.crop_equipment = lambda frame, box, margins, confidence, size: (
        [Detection("hardhat", helmet.box, crop_score)] if crop_score >= confidence else []
    )

    boxes, people = combined.predictions(frame, still=False)

    assert bool(boxes) == (expected == "present")
    assert ppe_states(people[0], pose=True)["hardhat"] == expected
