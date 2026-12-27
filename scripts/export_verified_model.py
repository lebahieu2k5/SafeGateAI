"""Export a checksummed local candidate without changing serving model records."""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
from pathlib import Path

from safegate.pipeline.cloud_artifacts import digest

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory under dist")
    parser.add_argument("--format", choices=("onnx", "engine"), default="onnx")
    parser.add_argument("--imgsz", type=int, default=512)
    args = parser.parse_args()
    weights, output = args.weights.resolve(), args.output.resolve()
    if not weights.is_relative_to(ROOT) or digest(weights) != args.sha256.lower():
        parser.error("Source outside project or SHA-256 mismatch")
    if not output.is_relative_to(ROOT / "dist") or output.exists() or not 320 <= args.imgsz <= 1280:
        parser.error("Use a new dist subdirectory and imgsz 320–1280")
    import torch
    if args.format == "engine" and (not torch.cuda.is_available() or importlib.util.find_spec("tensorrt") is None):
        parser.error("TensorRT requires a compatible NVIDIA CUDA GPU and preinstalled TensorRT; CPU unchanged")
    # No autoinstall or global runtime upgrades.
    import os
    os.environ["YOLO_AUTOINSTALL"] = "false"
    output.mkdir(parents=True)
    os.environ["YOLO_CONFIG_DIR"] = str(output / "yolo")
    from ultralytics import YOLO
    target = output / weights.name
    shutil.copy2(weights, target)
    model = YOLO(str(target))
    exported = Path(model.export(format=args.format, imgsz=args.imgsz, dynamic=False,
                                 simplify=False, device=0 if args.format == "engine" else "cpu",
                                 half=False, batch=1, **({"opset": 17} if args.format == "onnx" else {"workspace": 1})))
    record = {"source_sha256": args.sha256.lower(), "file": exported.relative_to(ROOT).as_posix(),
              "bytes": exported.stat().st_size, "sha256": digest(exported), "names": model.names,
              "format": args.format, "promotion": False}
    (output / "export_record.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())