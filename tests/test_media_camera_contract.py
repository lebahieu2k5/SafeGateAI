"""Regression coverage for browser-shaped JPEGs without opening a physical camera."""

from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from safegate.vision.media_web import FrameDetector, Inspection, create_media_app


@pytest.mark.parametrize(("width", "height"), [(640, 480), (640, 360), (360, 640)])
def test_camera_api_preserves_jpeg_size_and_recovers_from_a_bad_frame(monkeypatch, width, height):
    detector = FrameDetector.__new__(FrameDetector)
    detector.combined = None
    observed = []

    def inspect(frame, confidence, *, still, camera):
        observed.append((frame.shape, confidence, still, camera))
        return Inspection([], [])

    monkeypatch.setattr(detector, "inspect_frame", inspect)
    success, encoded = cv2.imencode(".jpg", np.zeros((height, width, 3), dtype=np.uint8))
    assert success
    request_url = f"/api/detect?camera=true&stream_id={uuid4()}"
    with TestClient(create_media_app(Path("web/media"), detector), base_url="http://localhost") as client:
        assert client.post(request_url + "&timestamp=0", content=b"bad",
                           headers={"Content-Type": "image/jpeg"}).status_code == 422
        for index in range(1, 4):
            response = client.post(request_url + f"&timestamp={index / 5}", content=encoded.tobytes(),
                                   headers={"Content-Type": "image/jpeg"})
            assert response.json() == {"boxes": [], "people": []}
    assert observed == [((height, width, 3), .35, False, True)] * 3
