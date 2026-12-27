"""Paced local HTTP replay using the same decoded video at six playback rates."""

import argparse
import json
import time
from pathlib import Path
from statistics import mean, stdev
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

import cv2
import psutil


def percentile95(values):
    return sorted(values)[max(0, (95 * len(values) + 99) // 100 - 1)]


def measure(base, frames, fps, rate, wall, before, process):
    stream = uuid4()
    requested, late, warnings, switches = 0, 0, 0, 0
    first_warning = None
    last_index = -1
    new_ids = set()
    latencies, causes = [], []
    cpu_start = process.cpu_times()
    rss = process.memory_info().rss
    begin = time.perf_counter()
    while (elapsed := time.perf_counter() - begin) < wall:
        index = min(int(elapsed * rate * fps), len(frames) - 1)
        if index <= last_index:
            time.sleep(.003)
            continue
        last_index = index
        stamp = index / fps
        captured = time.perf_counter()
        ok, jpg = cv2.imencode(".jpg", frames[index], [cv2.IMWRITE_JPEG_QUALITY, 92])
        assert ok
        encoded = time.perf_counter()
        query = f"confidence=.35&stream_id={stream}&timestamp={stamp:.6f}"
        if not before:
            query += f"&frame_id={index + 1}&capture_timestamp={captured * 1000:.3f}"
        try:
            with urlopen(Request(base + "/api/detect?" + query, data=jpg.tobytes(),
                                 headers={"Content-Type": "image/jpeg"}), timeout=20) as reply:
                body = json.load(reply)
        except HTTPError as error:
            causes.append(error.code)
            time.sleep(.5)
            continue
        received = time.perf_counter()
        requested += 1
        latencies.append(((received - captured) * 1000, (encoded - captured) * 1000))
        age = (received - begin) * rate - stamp
        if age > .9:
            late += 1
        if age <= (1.6 * rate if before else min(1.6 * rate, .9)):
            ids = {p["track_id"] for p in body["people"] if "track_id" in p}
            switches += len(ids - new_ids) if new_ids else 0
            new_ids = ids
            if any("missing" in p["states"].values() for p in body["people"]):
                warnings += 1
                if first_warning is None:
                    first_warning = received - begin
        rss = max(rss, process.memory_info().rss)
        if before:
            time.sleep(.075)
    duration = time.perf_counter() - begin
    cpu_end = process.cpu_times()
    return {"requests": requested, "fps": requested / duration, "late_900ms_media": late,
            "p95_ms": percentile95([x[0] for x in latencies]), "mean_ms": mean(x[0] for x in latencies),
            "jpeg_ms": mean(x[1] for x in latencies), "warning_samples": warnings,
            "first_warning_s": first_warning, "new_track_ids_between_samples": switches,
            "unselected_source_frames": max(0, last_index + 1 - requested),
            "rss_mib": rss / (1024 ** 2), "server_cpu_core_pct": 100 * (
                cpu_end.user + cpu_end.system - cpu_start.user - cpu_start.system) / duration, "http_errors": causes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("before", "after"))
    parser.add_argument("port", type=int)
    parser.add_argument("pid", type=int)
    parser.add_argument("--video", default="data/raw_videos/videooo/videoplayback.mp4")
    parser.add_argument("--wall", type=float, default=2.2)
    parser.add_argument("--out", type=Path, default=Path("dist/realtime-review"))
    args = parser.parse_args()
    cap = cv2.VideoCapture(args.video)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    assert fps > 0
    for _ in range(int((args.wall * 2 + .5) * fps) + 1):
        ok, frame = cap.read()
        if not ok:
            break
        scale = min(1, 640 / max(frame.shape[:2]))
        frames.append(cv2.resize(frame, (round(frame.shape[1] * scale), round(frame.shape[0] * scale)),
                                 interpolation=cv2.INTER_AREA))
    cap.release()
    base = f"http://127.0.0.1:{args.port}"
    process = psutil.Process(args.pid)
    measure(base, frames, fps, 1., .7, args.phase == "before", process)
    results = {}
    for rate in (.25, .5, .75, 1., 1.5, 2.):
        samples = [measure(base, frames, fps, rate, args.wall, args.phase == "before", process) for _ in range(5)]
        results[str(rate)] = {"samples": samples, "stats": {
            k: [mean(series), stdev(series)] for k in samples[0]
            if len(series := [item[k] for item in samples if isinstance(item[k], (float, int))]) >= 2
        }}
        print(rate, results[str(rate)]["stats"]["fps"], results[str(rate)]["stats"]["p95_ms"], flush=True)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"http-{args.phase}.json").write_text(json.dumps({
        "source_fps": fps, "duration_wall_s": args.wall, "rates": results,
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
