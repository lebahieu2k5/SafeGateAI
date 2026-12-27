"""Stage a separate, checksummed gloves/boots Kaggle fine-tuning dataset."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CLASSES = ["boots", "gloves"]
EXPECTED_SEED = "867edd775cc3b0dac7b77c65b50a9acd372c512ba558be137b634f8d1fe5253a"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def payload_files(output: Path) -> list[Path]:
    """Kaggle consumes upload metadata instead of mounting it as a data file."""
    return sorted(p for p in output.rglob("*") if p.is_file()
                  and p.name not in {"dataset-metadata.json", "checksums.sha256"})


def detection_row(line: str) -> tuple[str, bool]:
    """Convert a normalized polygon or validate a detection, retaining class IDs."""
    fields = line.split()
    if len(fields) < 5:
        raise ValueError("Label needs a class and coordinates")
    class_id = int(fields[0])
    values = [float(value) for value in fields[1:]]
    if class_id not in (0, 1) or any(not math.isfinite(v) or not 0 <= v <= 1 for v in values):
        raise ValueError("Invalid class or normalized coordinates")
    polygon = len(values) != 4
    if polygon:
        if len(values) < 6 or len(values) % 2:
            raise ValueError("Polygon needs at least three xy pairs")
        xs, ys = values[::2], values[1::2]
        x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
        x, y, w, h = (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1
    else:
        x, y, w, h = values
    if not (w > 0 and h > 0 and -1e-6 <= x - w / 2 <= x + w / 2 <= 1 + 1e-6
            and -1e-6 <= y - h / 2 <= y + h / 2 <= 1 + 1e-6):
        raise ValueError("Degenerate or out-of-frame bounding box")
    return f"{class_id} {x:.10g} {y:.10g} {w:.10g} {h:.10g}", polygon


def prepare(source: Path, checkpoint: Path, output: Path, owner: str) -> dict[str, Any]:
    from PIL import Image

    source, checkpoint, output = source.resolve(), checkpoint.resolve(), output.resolve()
    if ROOT not in output.parents or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("Output must be separate from source and inside the project")
    config = yaml.safe_load((source / "data.yaml").read_text(encoding="utf-8"))
    if config.get("names") != CLASSES or config.get("nc") != 2:
        raise ValueError("Expected exact class order boots, gloves")
    if digest(checkpoint) != EXPECTED_SEED:
        raise ValueError("Checkpoint differs from the inspected seed")
    records: list[dict[str, Any]] = []
    hashes: dict[str, str] = {}
    stems: dict[str, str] = {}
    counts: dict[str, Any] = {}
    for original, target in (("train", "train"), ("valid", "val")):
        images = sorted((source / original / "images").glob("*.jpg"))
        if not images:
            raise ValueError(f"Empty split: {original}")
        classes: Counter[int] = Counter()
        polygons = 0
        for image in images:
            with Image.open(image) as decoded:
                decoded.verify()
            label = source / original / "labels" / (image.stem + ".txt")
            text = label.read_text(encoding="utf-8")
            rows = []
            for line in text.splitlines():
                if not line.strip():
                    continue
                row, polygon = detection_row(line)
                polygons += polygon
                classes[int(row.split()[0])] += 1
                rows.append(row)
            sha = digest(image)
            group = image.stem.split(".rf.")[0]
            if (sha in hashes and hashes[sha] != target) or (group in stems and stems[group] != target):
                raise ValueError("Cross-split duplicate image or Roboflow source stem")
            hashes[sha], stems[group] = target, target
            records.append({"split": target, "image": image, "label": label,
                            "sha256": sha, "label_sha256": digest(label), "rows": rows})
        if set(classes) != {0, 1}:
            raise ValueError("Both classes must be represented in each split")
        counts[target] = {"images": len(images), "boxes": dict(classes), "polygons_converted": polygons}
    # Never overwrite a previous staging directory, checkpoint or source file.
    output.mkdir(parents=True, exist_ok=False)
    for record in records:
        folder = output / "dataset" / record["split"]
        (folder / "images").mkdir(parents=True, exist_ok=True)
        (folder / "labels").mkdir(parents=True, exist_ok=True)
        shutil.copy2(record["image"], folder / "images" / record["image"].name)
        (folder / "labels" / record["label"].name).write_text(
            "\n".join(record["rows"]) + ("\n" if record["rows"] else ""), encoding="utf-8")
    shutil.copy2(checkpoint, output / "seed.pt")
    manifest = {"schema": 1, "classes": CLASSES, "seed_sha256": EXPECTED_SEED,
                "source": str(source.relative_to(ROOT)), "source_metadata": config.get("roboflow"),
                "license_verification": "CC BY 4.0 in supplied YAML; remote page returned HTTP 403",
                "counts": counts, "test": "absent; validation is not independent gold",
                "limitations": ["camera/session independence not established", "boots safety certification not established"],
                "records": [{"split": r["split"], "image": r["image"].name,
                             "image_sha256": r["sha256"], "source_label_sha256": r["label_sha256"]}
                            for r in records]}
    (output / "source_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    metadata = {"title": "SafeGate Gloves Boots Fine Tune", "id": f"{owner}/safegate-gloves-boots-seed",
                "licenses": [{"name": "other"}]}
    # Kaggle dataset privacy is set by CLI create's default; never pass --public.
    (output / "dataset-metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    paths = payload_files(output)
    (output / "checksums.sha256").write_text("".join(
        f"{digest(p)}  {p.relative_to(output).as_posix()}\n" for p in paths), encoding="utf-8")
    if sum(p.stat().st_size for p in output.rglob("*") if p.is_file()) > 2_000_000_000:
        raise ValueError("Package exceeds 2 GB; do not upload")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "data/raw_videos_2/gan")
    parser.add_argument("--checkpoint", type=Path,
                        default=ROOT / "data/kaggle_results/ppe_train_yolo26n/best_gloves_boots.pt")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--owner", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.checkpoint, args.output, args.owner)["counts"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())