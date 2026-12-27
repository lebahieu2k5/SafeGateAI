"""Evaluate a trained model through Ultralytics."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--data", type=Path, default=Path("data/ppe.yaml"))
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output", type=Path, default=Path("docs/results/metrics.json"))
    args = parser.parse_args()
    if not args.weights.is_file():
        raise SystemExit(f"Weights not found: {args.weights}")
    if not args.data.is_file():
        raise SystemExit(f"Dataset config not found: {args.data}")
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Ultralytics chưa được cài. Chạy: python -m pip install -e \".[vision]\""
        ) from exc
    model = YOLO(str(args.weights))
    metrics = model.val(data=str(args.data), imgsz=args.imgsz,
                        device=args.device, batch=1, workers=0, plots=True)
    values = {key: float(value) for key, value in metrics.results_dict.items()
              if isinstance(value, (int, float))}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(values, indent=2), encoding="utf-8")
    print(values)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
