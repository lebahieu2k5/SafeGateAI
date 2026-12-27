"""OpenCV demo pipeline for one video/camera source."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import ExitStack
from typing import Any

from safegate.alerts import LocalAlertManager
from safegate.core.gate import GateEngine, GateEvent
from safegate.core.geometry import Point
from safegate.core.ppe import infer_ppe
from safegate.storage.sqlite import EventStore
from safegate.vision.combined_ppe import CombinedPPE
from safegate.vision.detector import (
    FRAME_ID,
    PPE_LOG,
    NullDetector,
    UltralyticsDetector,
)
from safegate.vision.ppe_warnings import ppe_states, warning_states
from safegate.vision.tracker import CentroidTracker, Track

LOGGER = logging.getLogger(__name__)


def _cv2() -> Any:
    try:
        import cv2
        return cv2
    except ImportError as exc:
        raise RuntimeError(
            "OpenCV is not installed. Run: python -m pip install -e '.[vision]'"
        ) from exc


class DemoPipeline:
    on_violation: Callable[[Any, Track, GateEvent], None] | None = None
    ppe_warnings = False

    def __init__(self, source: str | int, model: str | None,
                 required_ppe: list[str], line: tuple[Point, Point],
                 allowed_direction: str = "entering", image_size: int = 416,
                 confidence: float = 0.35, iou: float = 0.50,
                 database: str | None = "data/safegate.db",
                 sound: bool = True) -> None:
        self.source = int(source) if str(source).isdigit() else source
        self.required_ppe = required_ppe
        self._reference_line = line
        self.detector: NullDetector | UltralyticsDetector | CombinedPPE = (NullDetector() if not model else
                         UltralyticsDetector(model, confidence, iou, image_size))
        self.tracker = CentroidTracker()
        self.gate = GateEngine(line[0], line[1], required_ppe,
                               allowed_direction=allowed_direction,
                               dead_band=12.0)
        self.alerts = LocalAlertManager(sound=sound)
        self.store = EventStore(database) if database else None

    def run(self, display: bool = True, max_frames: int | None = None) -> int:
        frame_count = 0
        started = time.monotonic()
        with ExitStack() as cleanup:
            if self.store:
                cleanup.callback(self.store.close)
            cv2 = _cv2()
            capture = cv2.VideoCapture(self.source)
            cleanup.callback(capture.release)
            if not capture.isOpened():
                raise RuntimeError(f"Cannot open source: {self.source}")
            if display:
                cleanup.callback(cv2.destroyAllWindows)
            while True:
                ok, frame = capture.read()
                if not ok or frame is None:
                    break
                frame_count += 1
                height, width = frame.shape[:2]
                self.gate.line_start, self.gate.line_end = (
                    Point(point.x * width / 1920, point.y * height / 1080)
                    for point in self._reference_line
                )
                trace = FRAME_ID.set(frame_count) if PPE_LOG.isEnabledFor(logging.DEBUG) else None
                try:
                    detections = self.detector.predict(frame)
                finally:
                    if trace is not None:
                        FRAME_ID.reset(trace)
                tracks = self.tracker.update(detections)
                for track_id in self.gate.tracks.keys() - self.tracker.active_ids:
                    self.gate.forget(track_id)
                    self.alerts.forget(track_id)
                self._draw_line(cv2, frame)
                for track in tracks:
                    states = (ppe_states(track.detection, pose=True)
                              if isinstance(self.detector, CombinedPPE) else infer_ppe(track.detection.box,
                                       list(track.detection.detections),
                                       self.required_ppe))
                    event = self.gate.update(track.track_id, track.foot_point, states)
                    if trace is not None:
                        PPE_LOG.debug("frame=%d track_id=%d observed=%s ppe_status=%s gate_decision=%s",
                                      frame_count, track.track_id, states, self.gate.voter.current(track.track_id),
                                      event.decision if event is not None else "no_crossing")
                    if self.ppe_warnings:
                        self._draw_ppe_warning(cv2, frame, track, warning_states(
                            states, self.gate.voter.current(track.track_id),
                        ))
                    else:
                        self._draw_track(cv2, frame, track, self.gate.voter.current(track.track_id), event)
                    if event is not None:
                        event_id = self.store.save_event(event) if self.store else None
                        if event.decision.should_alert:
                            accepted = self.alerts.notify(event)
                            if accepted and self.store and event_id is not None:
                                self.store.save_alert(event_id, "local", "sent")
                            if accepted and self.on_violation is not None:
                                self.on_violation(frame, track, event)
                if display:
                    cv2.imshow("SafeGate AI - ESC/Q de thoat", frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (27, ord("q")):
                        break
                if max_frames is not None and frame_count >= max_frames:
                    break
        elapsed = max(time.monotonic() - started, 1e-9)
        LOGGER.info("Processed %d frames in %.2fs (%.2f FPS)",
                    frame_count, elapsed, frame_count / elapsed)
        return frame_count

    def _draw_line(self, cv2: Any, frame: Any) -> None:
        p1 = (int(self.gate.line_start.x), int(self.gate.line_start.y))
        p2 = (int(self.gate.line_end.x), int(self.gate.line_end.y))
        cv2.line(frame, p1, p2, (255, 180, 0), 2)
        cv2.putText(frame, "GATE LINE", (p1[0], max(20, p1[1] - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 180, 0), 2)

    @staticmethod
    def _draw_ppe_warning(cv2: Any, frame: Any, track: Track, states: dict[str, str]) -> None:
        box = track.detection.box
        for detection in track.detection.detections:
            if detection.label in {"hardhat", "safety-vest"}:
                item = detection.box
                cv2.rectangle(frame, (int(item.x1), int(item.y1)),
                              (int(item.x2), int(item.y2)), (75, 200, 0), 2)
        missing = [name for key, name in (("hardhat", "MU"), ("safety-vest", "AO"))
                   if states[key] == "missing"]
        if missing:
            text, color = "CANH BAO: THIEU " + " + ".join(missing), (32, 32, 255)
        elif "unknown" in states.values():
            text, color = "CHUA DU QUAN SAT", (0, 195, 255)
        else:
            text, color = "DU MU VA AO", (75, 200, 0)
        x, y = max(0, int(box.x1)), max(24, int(box.y1))
        cv2.rectangle(frame, (int(box.x1), int(box.y1)), (int(box.x2), int(box.y2)), color, 3)
        width, height = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, .55, 2)[0]
        x = min(x, max(0, frame.shape[1] - width - 10))
        cv2.rectangle(frame, (x, y - height - 9), (x + width + 9, y), color, -1)
        cv2.putText(frame, text, (x + 4, y - 5), cv2.FONT_HERSHEY_SIMPLEX, .55, (0, 0, 0), 2)

    def _draw_track(self, cv2: Any, frame: Any, track: Any,
                    states: dict[str, str], event: Any) -> None:
        box = track.detection.box
        missing = [name for name, state in states.items() if state == "missing"]
        if missing:
            status, color = "thieu " + ",".join(missing), (0, 0, 255)
        elif any(states.get(kind) != "present" for kind in self.required_ppe):
            status, color = "chua du quan sat", (0, 195, 255)
        else:
            status, color = "OK", (0, 180, 0)
        cv2.rectangle(frame, (int(box.x1), int(box.y1)),
                      (int(box.x2), int(box.y2)), color, 2)
        label = f"ID {track.track_id}: {status}"
        cv2.putText(frame, label, (int(box.x1), max(20, int(box.y1) - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        if event is not None and event.decision.should_alert:
            cv2.putText(frame, "CANH BAO PPE", (30, 45),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 3)
