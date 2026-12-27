import sys
from types import SimpleNamespace

import numpy as np
import pytest

from safegate.core.geometry import Box, Point
from safegate.core.ppe import Detection
from safegate.vision import pipeline as vision
from safegate.vision.detector import PersonDetection


def test_demo_forgets_state_when_tracker_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    read = iter([(True, frame)] * 3 + [(False, None)])
    capture = SimpleNamespace(isOpened=lambda: True, read=lambda: next(read), release=lambda: None)
    monkeypatch.setattr(vision, "_cv2", lambda: SimpleNamespace(VideoCapture=lambda source: capture))
    demo = vision.DemoPipeline("fixture", None, ["hardhat"],
                               (Point(400, 700), Point(1500, 700)), database=None)
    monkeypatch.setattr(demo, "_draw_line", lambda *args: None)
    monkeypatch.setattr(demo, "_draw_track", lambda *args: None)
    demo.tracker.max_missing = 1
    detections = iter([[PersonDetection(Box(20, 20, 60, 100), 1, ())], [], []])
    monkeypatch.setattr(demo.detector, "predict", lambda frame: next(detections))
    demo.alerts._last_alert[1] = 1.0

    assert demo.run(display=False) == 3
    assert demo.gate.tracks == {}
    assert demo.gate.voter._history == {}
    assert demo.alerts._last_alert == {}


def test_demo_scales_configured_line_on_non_square_frame(monkeypatch: pytest.MonkeyPatch) -> None:
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    capture = SimpleNamespace(isOpened=lambda: True, read=lambda: (True, frame), release=lambda: None)
    lines = []
    fake_cv2 = SimpleNamespace(VideoCapture=lambda source: capture,
                               line=lambda image, start, end, *_: lines.append((start, end)),
                               putText=lambda *args: None, FONT_HERSHEY_SIMPLEX=0)
    monkeypatch.setattr(vision, "_cv2", lambda: fake_cv2)
    demo = vision.DemoPipeline("fixture", None, [], (Point(300, 240), Point(600, 480)), database=None)

    assert demo.run(display=False, max_frames=1) == 1
    assert (demo.gate.line_start, demo.gate.line_end) == (Point(100, 80), Point(200, 160))
    assert lines == [((100, 80), (200, 160))]


def test_demo_cli_requires_only_ppe_in_the_default_model(monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import run_demo

    required_ppe = []

    def make_demo(source, model, required, line, **kwargs):
        required_ppe.extend(required)
        return SimpleNamespace(run=lambda **kwargs: 0)

    monkeypatch.setattr(sys, "argv", ["run_demo.py", "--no-display", "--no-sound"])
    monkeypatch.setattr(run_demo, "DemoPipeline", make_demo)
    assert run_demo.main() == 0
    assert required_ppe == ["hardhat", "safety-vest", "gloves"]


def test_demo_pairs_verified_e3_with_pose_without_loading_the_ppe_model_twice(monkeypatch):
    from scripts import run_demo

    model = "data/cloud_results/example/safegate-results/E3/best.onnx"
    pipeline = SimpleNamespace(run=lambda **kwargs: None)
    combined = object()

    def verify(value, *, allow_pose_pair=False):
        assert value == model and allow_pose_pair
        return value

    def make_demo(source, weights, required, line, **kwargs):
        assert weights is None
        assert required == ["hardhat", "safety-vest"]
        return pipeline

    monkeypatch.setattr(sys, "argv", ["run_demo.py", "--model", model, "--ppe-warnings", "--no-display"])
    monkeypatch.setattr(run_demo, "_photo_model", verify)
    monkeypatch.setattr(run_demo, "checked_model", lambda *_: "pose.pt")
    monkeypatch.setattr(run_demo, "CombinedPPE", lambda *_: combined)
    monkeypatch.setattr(run_demo, "DemoPipeline", make_demo)
    assert run_demo.main() == 0
    assert pipeline.detector is combined


@pytest.mark.parametrize("opened", [False, True], ids=["failed-open", "empty-frame"])
def test_demo_releases_resources_when_capture_fails(
    monkeypatch: pytest.MonkeyPatch, opened: bool,
) -> None:
    released = []
    capture = SimpleNamespace(isOpened=lambda: opened, read=lambda: (True, None),
                              release=lambda: released.append("capture"))
    monkeypatch.setattr(vision, "_cv2", lambda: SimpleNamespace(VideoCapture=lambda source: capture))
    demo = vision.DemoPipeline("fixture", None, [], (Point(400, 700), Point(1500, 700)), database=None)
    demo.store = SimpleNamespace(close=lambda: released.append("store"))
    if opened:
        assert demo.run(display=False) == 0
    else:
        with pytest.raises(RuntimeError, match="Cannot open source"):
            demo.run(display=False)
    assert released == ["capture", "store"]


def test_live_warning_waits_for_votes_and_hides_occluded_helmet(monkeypatch):
    frame = np.zeros((300, 500, 3), dtype=np.uint8)
    capture = SimpleNamespace(isOpened=lambda: True, read=lambda: (True, frame.copy()),
                              release=lambda: None)
    monkeypatch.setattr(vision, "_cv2", lambda: SimpleNamespace(VideoCapture=lambda _: capture))
    demo = vision.DemoPipeline("fixture", None, ["hardhat", "safety-vest"],
                               (Point(400, 700), Point(1500, 700)), database=None, sound=False)
    demo.ppe_warnings = True
    head = Detection("head", Box(204, 14, 226, 38), .9)
    vest = Detection("safety-vest", Box(202, 39, 229, 83), .9)
    boxes = Box(200, 8, 235, 120)
    sequence = iter([PersonDetection(boxes, .95, (head, vest))] * 5
                    + [PersonDetection(boxes, .95, (vest,))])
    monkeypatch.setattr(demo.detector, "predict", lambda _: [next(sequence)])
    monkeypatch.setattr(demo, "_draw_line", lambda *_: None)
    displayed = []
    monkeypatch.setattr(demo, "_draw_ppe_warning",
                        lambda _cv, _frame, _track, states: displayed.append(states))
    assert demo.run(display=False, max_frames=6) == 6
    assert [item["hardhat"] for item in displayed] == ["unknown"] * 4 + ["missing", "unknown"]
    assert displayed[-1]["safety-vest"] == "present"
