"""SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from safegate.core.geometry import Box, Point
from safegate.core.ppe import Detection
from safegate.storage.sqlite import EventStore
from safegate.vision import pipeline as vision
from safegate.vision.detector import PersonDetection


def make_person(x: int, foot: int, hat: bool, vest: bool, visible: bool) -> PersonDetection:
    top = foot - 140
    box = Box(x - 40, top, x + 40, foot)
    detections = []
    if visible:
        detections.append(Detection("head", Box(x - 20, top + 5, x + 20, top + 30)))
        if hat:
            detections.append(Detection("hardhat", Box(x - 22, top, x + 22, top + 18)))
    if vest:
        detections.append(Detection("safety-vest", Box(x - 25, top + 35, x + 25, top + 80)))
    return PersonDetection(box, 1.0, tuple(detections))


@pytest.mark.parametrize(
    ("hat", "vest", "occluded", "nearby", "trajectory", "expected"),
    [
        (True, True, (), False, (185, 195, 205, 215, 233, 245, 255), ()),
        (False, True, (), False, (185, 195, 205, 215, 233, 245, 255), ("hardhat",)),
        (True, False, (), False, (185, 195, 205, 215, 233, 245, 255), ("safety-vest",)),
        (False, False, (), False, (185, 195, 205, 215, 233, 245, 255), ("hardhat", "safety-vest")),
        (True, True, (2, 3, 4), False, (185, 195, 205, 215, 233, 245, 255), ()),
        (False, True, (), True, (185, 195, 205, 215, 233, 245, 255), ("hardhat",)),
        (False, True, (), False, (185, 195, 205, 218, 233, 239, 228, 219, 201), None),
        (False, True, (), False, (185, 195, 205, 215, 233, 245, 255, 230, 200), ("hardhat",)),
        (False, True, (), False, (280, 260, 253, 230, 200, 230, 260), ("hardhat",)),
    ],
    ids=["compliant", "missing-hat", "missing-vest", "critical", "occlusion",
         "two-tracks", "inside-dead-band", "entry-then-exit", "exit-then-entry"],
)
def test_demo_gate_events_and_alert_rows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, hat: bool, vest: bool,
    occluded: tuple[int, ...], nearby: bool, trajectory: tuple[int, ...],
    expected: tuple[str, ...] | None,
) -> None:
    cv2 = vision._cv2()
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    capture = SimpleNamespace(isOpened=lambda: True, read=lambda: (True, frame.copy()), release=lambda: None)
    monkeypatch.setattr(cv2, "VideoCapture", lambda source: capture)
    database = tmp_path / "events.db"
    demo = vision.DemoPipeline("fixture", None, ["hardhat", "safety-vest"],
                               (Point(400, 700), Point(1500, 700)), database=str(database), sound=False)
    frames = []
    for index, foot in enumerate(trajectory):
        people = [make_person(240, foot, hat, vest, index not in occluded)]
        if nearby:
            people.append(make_person(390, foot, True, True, True))
        frames.append(people)
    sequence = iter(frames)
    monkeypatch.setattr(demo.detector, "predict", lambda frame: next(sequence))
    assert demo.run(display=False, max_frames=len(trajectory)) == len(trajectory)

    store = EventStore(database)
    try:
        events = sorted(store.list_events(), key=lambda event: int(str(event["track_id"])))
        if expected is None:
            assert events == []
        else:
            assert len(events) == (2 if nearby else 1)
            # This occlusion fixture crosses before five usable head observations.
            severity = "uncertain" if occluded else {0: "ok", 1: "warning", 2: "critical"}[len(expected)]
            assert (events[0]["direction"], events[0]["severity"], events[0]["missing_ppe"]) == (
                "entering", severity, list(expected),
            )
            if nearby:
                assert (events[1]["track_id"], events[1]["severity"], events[1]["missing_ppe"]) == (2, "ok", [])
        alerts = store.connection.execute("SELECT event_id, channel, status FROM alerts").fetchall()
        assert alerts == ([(events[0]["id"], "local", "sent")] if expected else [])
    finally:
        store.close()
