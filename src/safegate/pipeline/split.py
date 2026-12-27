from __future__ import annotations

import csv
import hashlib
import random
import shutil
from pathlib import Path

from .common import gold_hashes


def split_dataset(manifest: Path, output: Path, ratio: float = .85, seed: int = 42) -> dict[str, int]:
    with manifest.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    reserved = gold_hashes(rows)
    if reserved:
        protected_suffixes = {_output_suffix(digest) for digest in reserved}
        for split in ("train", "val"):
            staged = output / "images" / split
            if any(path.is_file() and path.stem.rsplit("__", 1)[-1] in protected_suffixes
                   for path in staged.glob("*")):
                raise ValueError("Existing train/val output contains a gold image. Use a clean output.")
    train = [r for r in rows if r["split"] == "train_pool" and r["label_path"]
             and r["sha256"] not in reserved]
    gold = [r for r in rows if r["split"] == "gold" and r["label_path"]]
    groups: dict[str, list[dict[str, str]]] = {}
    for row in train:
        group = Path(row["path"]).stem.split("__", 1)[0]
        groups.setdefault(group, []).append(row)
    keys = list(groups); random.Random(seed).shuffle(keys)  # nosec B311: deterministic split
    cut = max(1, round(len(keys) * ratio)) if keys else 0
    assignments = {key: "train" if i < cut else "val" for i, key in enumerate(keys)}
    staged_hashes = {
        split: {path.stem.rsplit("__", 1)[-1]
                for path in (output / "images" / split).glob("*") if path.is_file()}
        for split in ("train", "val")
    }
    for row in train:
        group = Path(row["path"]).stem.split("__", 1)[0]
        staged_hashes[assignments[group]].add(_output_suffix(row["sha256"]))
    if staged_hashes["train"] & staged_hashes["val"]:
        raise ValueError("Cannot stage the same image in train and val. Check duplicates or use a clean output.")
    counts = {"train": 0, "val": 0, "test": 0}
    for row in train:
        split = assignments[Path(row["path"]).stem.split("__", 1)[0]]
        _copy(row, output, split); counts[split] += 1
    for row in gold:
        _copy(row, output, "test"); counts["test"] += 1
    return counts


def _copy(row: dict[str, str], output: Path, split: str) -> None:
    image = Path(row["path"]); label = Path(row["label_path"])
    # Preserve uniqueness when two source folders contain the same basename.
    suffix = _output_suffix(row["sha256"])
    target_stem = f"{image.stem}__{suffix}"
    target_image = output / "images" / split / f"{target_stem}{image.suffix.lower()}"
    target_label = output / "labels" / split / f"{target_stem}.txt"
    target_image.parent.mkdir(parents=True, exist_ok=True); target_label.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(image, target_image); shutil.copy2(label, target_label)


def _output_suffix(digest: str) -> str:
    return hashlib.sha256(digest.encode("ascii")).hexdigest()[:10]
