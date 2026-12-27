"""Measure model inference throughput and latency on a local source."""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--source", default="data/video/demo.mp4")
    parser.add_argument("--output", type=Path, default=Path("docs/results/inference_benchmark.csv"))
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--threads", type=int, help="Số luồng CPU của PyTorch")
    parser.add_argument("--warmup", type=int, default=5)
    parser.add_argument("--frames", type=int, default=100)
    args = parser.parse_args()
    if not args.weights.is_file():
        raise SystemExit(f"Weights not found: {args.weights}")
    try:
        import cv2
        import torch
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("Cần cài vision extras: python -m pip install -e \".[vision]\"") from exc
    if args.threads is not None:
        if args.threads < 1:
            parser.error("--threads phải lớn hơn 0")
        torch.set_num_threads(args.threads)
        if args.warmup < 1:
            parser.error("--threads cần ít nhất một khung warmup để khởi tạo backend")
    try:
        from psutil import Process

        process = Process()
    except ImportError:
        process = None
    model = YOLO(str(args.weights), task="detect")
    capture = cv2.VideoCapture(int(args.source) if str(args.source).isdigit() else args.source)
    if not capture.isOpened():
        raise SystemExit(f"Cannot open source: {args.source}")
    values: list[float] = []
    peak_rss = 0
    count = 0
    try:
        while count < args.warmup + args.frames:
            ok, frame = capture.read()
            if not ok:
                break
            start = time.perf_counter()
            model.predict(frame, imgsz=args.imgsz, device=args.device, verbose=False)
            elapsed = time.perf_counter() - start
            if count == 0 and args.threads is not None:
                # Ultralytics selects a device on the first call and resets CPU threads.
                torch.set_num_threads(args.threads)
            if count >= args.warmup:
                values.append(elapsed)
                if process is not None:
                    peak_rss = max(peak_rss, process.memory_info().rss)
            count += 1
    finally:
        capture.release()
    if not values:
        raise SystemExit("No frames measured")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    mean = sum(values) / len(values)
    backend = "ultralytics-onnxruntime" if args.weights.suffix.lower() == ".onnx" else "ultralytics"
    row = {"backend": backend, "device": args.device, "imgsz": args.imgsz,
           "frames": len(values), "mean_latency_ms": mean * 1000,
           "p95_latency_ms": sorted(values)[max(0, round(len(values) * .95) - 1)] * 1000,
           "fps": 1 / mean, "torch_threads": torch.get_num_threads(),
           "sampled_peak_rss_mib": peak_rss / 1024**2 if process is not None else None}
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=row.keys())
        writer.writeheader()
        writer.writerow(row)
    print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
