"""Measure local WebM export and pre-scan on the same short fixture."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter
from urllib.request import Request, urlopen

import cv2


def decode_digest(path):
    capture = cv2.VideoCapture(str(path))
    digest = hashlib.sha256()
    count = 0
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                return count, digest.hexdigest()
            digest.update(frame.tobytes())
            count += 1
    finally:
        capture.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before_port", type=int)
    parser.add_argument("after_port", type=int)
    parser.add_argument("clip", type=Path)
    args = parser.parse_args()
    data = args.clip.read_bytes()
    out = Path("dist/realtime-review")
    out.mkdir(parents=True, exist_ok=True)
    samples = {"before": [], "after": [], "timeline": []}
    digests = set()
    for repeat in range(6):
        for key, port in (("before", args.before_port), ("after", args.after_port), ("timeline", args.after_port)):
            mode = "timeline" if key == "timeline" else "media"
            url = f"http://127.0.0.1:{port}/api/export?extension=mp4&output_mode={mode}"
            start = perf_counter()
            with urlopen(Request(url, data=data), timeout=30) as response:
                output = response.read()
            elapsed = perf_counter() - start
            if repeat:
                samples[key].append(elapsed)
            if key == "timeline":
                frame_count = len(json.loads(output)["frames"])
                assert frame_count > 0
            else:
                path = out / f"offline-{key}.webm"
                path.write_bytes(output)
                digest = decode_digest(path)
                assert digest[0] > 0
                digests.add(digest)
    assert len(digests) == 1, digests
    report = {key: {"mean_s": mean(rows), "sd_s": stdev(rows), "samples_s": rows} for key, rows in samples.items()}
    report["decoded_video"] = list(digests.pop())
    report["timeline_samples"] = frame_count
    (out / "offline.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
