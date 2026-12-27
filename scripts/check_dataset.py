"""Validate a lightweight YOLO dataset layout without external packages."""

from __future__ import annotations

import argparse
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
CLASS_COUNT = 5


def check_dataset(root: Path) -> list[str]:
    errors: list[str] = []
    for split in ("train", "val", "test"):
        image_dir = root / "images" / split
        label_dir = root / "labels" / split
        if not image_dir.is_dir():
            errors.append(f"missing directory: {image_dir}")
        if not label_dir.is_dir():
            errors.append(f"missing directory: {label_dir}")
        if image_dir.is_dir() and label_dir.is_dir():
            images = {p.stem for p in image_dir.iterdir()
                      if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES}
            labels = {p.stem for p in label_dir.glob("*.txt")}
            for stem in sorted(images - labels):
                errors.append(f"missing label for image: {split}/{stem}")
            for label_file in sorted(label_dir.glob("*.txt")):
                for line_number, line in enumerate(
                        label_file.read_text(encoding="utf-8").splitlines(), 1):
                    fields = line.split()
                    if len(fields) != 5:
                        errors.append(f"invalid label fields: {label_file}:{line_number}")
                        continue
                    try:
                        class_id = int(fields[0])
                        coords = [float(value) for value in fields[1:]]
                    except ValueError:
                        errors.append(f"non-numeric label: {label_file}:{line_number}")
                        continue
                    if not 0 <= class_id < CLASS_COUNT:
                        errors.append(f"class id out of range: {label_file}:{line_number}")
                    if any(not 0 <= value <= 1 for value in coords):
                        errors.append(f"coordinates outside [0,1]: {label_file}:{line_number}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    errors = check_dataset(args.data)
    if errors:
        print("DATASET INVALID")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("DATASET OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
