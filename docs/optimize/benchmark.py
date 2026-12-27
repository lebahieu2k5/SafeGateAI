"""Measure the CPU image and video path in independent processes."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, stdev
from typing import Any

OUT = Path("dist/optimize")


def measure_video() -> dict[str, Any]:
    import cv2
    import psutil

    from safegate.vision.combined_ppe import checked_model
    from safegate.vision.media_web import FrameDetector

    root = Path.cwd()
    start = time.perf_counter()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from scripts.run_demo import default_model

    ppe = default_model(root)
    pose_name = json.loads((root / "configs/ppe_pose_model.json").read_text(encoding="utf-8"))["file"]
    pose = checked_model(root, "ppe_pose_model.json", pose_name)
    model = FrameDetector(str(ppe), pose=pose)
    values = {"startup_ms": (time.perf_counter() - start) * 1000}
    assert model.combined is not None
    stages = {name: 0. for name in ("preprocess", "inference", "postprocess")}

    def collect_stages(predictor: Any) -> None:
        for result in predictor.results:
            for name in stages:
                stages[name] += result.speed[name]

    model.combined.detector.model.add_callback("on_predict_batch_end", collect_stages)
    model.combined.pose.add_callback("on_predict_batch_end", collect_stages)
    digest = hashlib.sha256()
    source = cv2.VideoCapture("data/raw_videos/videooo/videoplayback.mp4")
    read_ms = detect_ms = 0.
    peak = psutil.Process().memory_info().rss
    try:
        for index in range(9):
            begin = time.perf_counter()
            ok, frame = source.read()
            read = time.perf_counter()
            if not ok:
                raise ValueError("Expected nine decodable video frames")
            inspection = model.inspect_frame(frame, .35, still=False)
            end = time.perf_counter()
            if index:
                read_ms += (read - begin) * 1000
                detect_ms += (end - read) * 1000
                digest.update(repr(inspection).encode("utf-8"))
            else:
                for name in stages:
                    stages[name] = 0.
            peak = max(peak, psutil.Process().memory_info().rss)
    finally:
        source.release()
    if not all(stages.values()):
        raise RuntimeError("Expected timings from the PPE and pose predictors")
    return {**values, "read_ms_per_frame": read_ms / 8,
            "detect_ms_per_frame": detect_ms / 8,
            "fps_read_detect": 8000 / (read_ms + detect_ms), "sampled_peak_rss_mib": peak / 1024**2,
            **{f"predictor_{name}_ms_per_frame": total / 8 for name, total in stages.items()},
            "output_sha256": digest.hexdigest()}


def main() -> None:
    if sys.argv[1:] == ["--video-worker"]:
        print(json.dumps(measure_video()))
        return
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("baseline", "after"))
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    values = defaultdict(list)
    output_digests = set()
    for _ in range(5):
        raw = subprocess.check_output(  # nosec B603 - fixed local worker.
            [sys.executable, __file__, "--video-worker"], timeout=120,
        )
        result = json.loads(raw.decode().splitlines()[-1])
        output_digests.add(result.pop("output_sha256"))
        for name, value in result.items():
            values[name].append(value)
    if len(output_digests) != 1:
        raise RuntimeError("Output changed between identical runs")
    raw_output = {"samples": values, "output_sha256": output_digests.pop()}
    (OUT / f"{args.phase}-raw.json").write_text(json.dumps(raw_output), encoding="utf-8")
    with (OUT / f"{args.phase}.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["metric", "mean", "stdev", "runs", "command", "utc"])
        for name, samples in values.items():
            writer.writerow([name, mean(samples), stdev(samples), len(samples),
                             f"python docs/optimize/benchmark.py {args.phase}", datetime.now(timezone.utc).isoformat()])


if __name__ == "__main__":
    main()
