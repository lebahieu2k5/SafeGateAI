from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import cv2
import numpy as np
from fastapi.testclient import TestClient

from safegate.core.voting import TemporalVoter
from safegate.vision.combined_ppe import CombinedPPE
from safegate.vision.media_web import FrameDetector, Inspection, create_media_app


def test_timed_stream_rejects_duplicate_or_out_of_order_frames_before_inference():
    class Inspector:
        calls = 0

        def inspect(self, payload, confidence, *, still=True):
            assert not still
            self.calls += 1
            return Inspection([], [])

    detector = Inspector()
    stream = str(uuid4())
    with TestClient(create_media_app(Path("web/media"), detector), base_url="http://localhost") as client:
        def detect(frame_id, stamp):
            return client.post("/api/detect", params={
                "stream_id": stream, "timestamp": stamp, "frame_id": frame_id, "capture_timestamp": 512.5,
            }, content=b"frame", headers={"Content-Type": "image/jpeg"})

        first = detect(2, .5)
        assert first.json()["frame"] == {
            "stream_id": stream, "frame_id": 2, "timestamp": .5, "capture_timestamp": 512.5,
        }
        assert detect(2, .6).status_code == 409
        assert detect(3, .5).status_code == 409
        assert detect(1, .2).status_code == 409
        assert detect(3, .6).is_success
    assert detector.calls == 2


def test_video_voting_cannot_confirm_from_observations_older_than_its_window():
    voter = TemporalVoter(max_age_seconds=3)
    for at in (0., .1, .2, .3):
        assert voter.update(1, {"hardhat": "missing"}, timestamp=at)["hardhat"] == "unknown"
    for at in (3.5, 3.6, 3.7, 3.8):
        assert voter.update(1, {"hardhat": "missing"}, timestamp=at)["hardhat"] == "unknown"
    assert voter.update(1, {"hardhat": "missing"}, timestamp=3.9)["hardhat"] == "missing"


def test_pre_scan_returns_decode_timestamps_without_encoding_a_second_video(monkeypatch):
    positions = (100., 210., 390., 480., 640., 770.)
    index = -1
    frame = np.zeros((120, 160, 3), dtype=np.uint8)

    def read():
        nonlocal index
        index += 1
        return (True, frame) if index < len(positions) else (False, None)

    monkeypatch.setattr(cv2, "VideoCapture", lambda _: SimpleNamespace(read=read, release=lambda: None,
                        get=lambda prop: 8. if prop == cv2.CAP_PROP_FPS else positions[index]))
    detector = FrameDetector.__new__(FrameDetector)
    detector.combined = None
    monkeypatch.setattr(detector, "inspect_frame", lambda *_args, **_kwargs: Inspection([], []))
    with TestClient(create_media_app(Path("web/media"), detector), base_url="http://localhost") as client:
        response = client.post("/api/export?extension=mp4&output_mode=timeline", content=b"local video")
        assert response.json() == {"frames": [
            {"at": at, "boxes": [], "people": []} for at in (0., .29, .54)
        ]}
        assert client.post("/api/export?extension=jpg&output_mode=timeline", content=b"image").status_code == 415


def test_parallel_video_runs_pose_and_ppe_for_one_frame():
    started = Event()
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    combined = CombinedPPE.__new__(CombinedPPE)

    def detect(image, **kwargs):
        assert image is frame
        started.set()
        return []

    def pose(image):
        assert image is frame and started.wait(1)
        return []

    combined.detector = SimpleNamespace(detect=detect, fixed_input_size=(640, 640))
    combined.pose_observations = pose
    with ThreadPoolExecutor(max_workers=1) as executor:
        combined.ppe_executor = executor
        assert combined.explicit_predictions(frame, still=False, detailed=False, camera=False) == ([], [])
