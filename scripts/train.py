"""Train a small PPE detector through the optional Ultralytics dependency."""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path("data/ppe.yaml"))
    parser.add_argument("--model", default="yolo26n.pt")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--project", default="runs/train")
    parser.add_argument("--name", default="ppe_nano_cpu")
    args = parser.parse_args()
    if not args.data.is_file():
        raise SystemExit(f"Dataset config not found: {args.data}")
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Ultralytics chưa được cài. Chạy: python -m pip install -e \".[vision]\""
        ) from exc
    model = YOLO(args.model)
    model.train(data=str(args.data), epochs=args.epochs, imgsz=args.imgsz,
                device=args.device, batch=1, workers=0, cache=False,
                project=args.project, name=args.name, pretrained=True,
                patience=10, verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
