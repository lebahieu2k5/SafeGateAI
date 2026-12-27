"""Create a tiny synthetic video for OpenCV smoke testing."""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data/video/smoke.mp4"))
    parser.add_argument("--frames", type=int, default=30)
    args = parser.parse_args()
    try:
        import cv2
        import numpy as np
    except ImportError as exc:
        raise SystemExit("Cần cài OpenCV và numpy để tạo video test") from exc
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
    writer = cv2.VideoWriter(str(args.output), fourcc,
                             10.0, (640, 480))
    if not writer.isOpened():
        raise SystemExit(f"Không mở được video writer: {args.output}")
    try:
        for index in range(args.frames):
            frame = np.full((480, 640, 3), 235, dtype=np.uint8)
            y = 80 + index * 8
            cv2.line(frame, (80, 240), (560, 240), (255, 180, 0), 2)
            cv2.rectangle(frame, (250, y), (390, y + 260), (80, 80, 80), 3)
            cv2.putText(frame, "SafeGate smoke video", (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (20, 20, 20), 2)
            writer.write(frame)
    finally:
        writer.release()
    print(f"Created {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
