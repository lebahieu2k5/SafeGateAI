"""Generate a small, explicitly non-reportable SafeGate fixture."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

import cv2
import numpy as np

from safegate.pipeline.common import SYNTHETIC_MARKER, SYNTHETIC_WARNING

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data") / SYNTHETIC_MARKER)
    parser.add_argument("--images", type=int, default=120)
    args = parser.parse_args()
    root = args.output.resolve()
    if root.is_relative_to((ROOT / "data/inbox").resolve()):
        parser.error("Synthetic fixtures cannot be written to the project inbox")
    if not any(SYNTHETIC_MARKER in part.upper() for part in root.parts):
        parser.error(f"Output must be in a folder containing {SYNTHETIC_MARKER}")
    try:
        root.mkdir(parents=True)
    except FileExistsError:
        parser.error("Output already exists. Choose a new synthetic directory")
    train = root / "inbox/train_pool"
    gold = root / "inbox/gold"
    for path in (train, gold):
        (path / "images").mkdir(parents=True, exist_ok=True)
        (path / "labels").mkdir(parents=True, exist_ok=True)
    names = "person\nhead\nhardhat\nsafety-vest\ngloves\n"
    (root / "names.txt").write_text(names, encoding="utf-8")
    for index in range(args.images):
        target = gold if index >= args.images - max(20, args.images // 6) else train
        name = f"cam01_vid{index // 20:02d}__frame{index:04d}"
        image = np.full((240, 320, 3), 230, dtype=np.uint8)
        cv2.rectangle(image, (100, 40), (220, 220), (80, 80, 80), 2)
        cv2.circle(image, (160, 75), 28, (40, 180, 220), -1)
        cv2.putText(image, f"SYNTHETIC {index:04d}", (5, 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (40, 40, 40), 1)
        cv2.imwrite(str(target / "images" / f"{name}.jpg"), image)
        (target / "labels" / f"{name}.txt").write_text(
            "0 0.5 0.54 0.38 0.75\n1 0.5 0.35 0.18 0.16\n2 0.5 0.30 0.18 0.14\n"
            "3 0.5 0.55 0.30 0.30\n4 0.38 0.58 0.08 0.08\n",
            encoding="utf-8",
        )
    # Explicit bad cases for security/quality tests, kept outside inbox.
    (root / "bad_image.jpg").write_bytes(b"not an image")
    (root / "unknown_class.txt").write_text("99 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    with zipfile.ZipFile(root / "zip_slip.zip", "w") as archive:
        archive.writestr("../../escape.txt", "must never extract")
    (root / "README.txt").write_text(SYNTHETIC_WARNING + "\n", encoding="utf-8")
    (root / "metadata.json").write_text(json.dumps({"warning": SYNTHETIC_WARNING}), encoding="utf-8")
    print(f"Created {root} with {args.images} synthetic images")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
