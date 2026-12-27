from types import SimpleNamespace

import cv2
import numpy as np

from safegate.vision.media_export import export_media
from safegate.vision.media_web import Inspection


def test_export_reuses_frames_that_already_match_output_size(tmp_path, monkeypatch):
    frames = [np.zeros((480, 640, 3), dtype=np.uint8) for _ in range(2)]
    decoded = iter([(True, frame) for frame in frames] + [(False, None)])
    output = tmp_path / "out.webm"
    output.write_bytes(b"test")
    written = []
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: SimpleNamespace(
        get=lambda _: 24., read=lambda: next(decoded), release=lambda: None,
    ))
    class Writer:
        fourcc = staticmethod(lambda *_: 0)

        def __new__(cls, *_):
            return SimpleNamespace(isOpened=lambda: True, write=written.append, release=lambda: None)

    monkeypatch.setattr(cv2, "VideoWriter", Writer)

    export_media(tmp_path / "input.mp4", output, lambda *_: Inspection([], []), lambda: False)

    assert len(written) == len(frames)
    assert all(actual is original for actual, original in zip(written, frames, strict=True))
