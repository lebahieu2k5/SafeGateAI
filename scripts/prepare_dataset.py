"""Normalize YOLO class IDs and split samples by group without frame leakage.

Input labels are expected in ``input/images`` and ``input/labels``. A group is
read from the filename prefix before the first ``__`` by default, so frames
named ``site01__video03__0001.jpg`` stay in one split.
"""

from __future__ import annotations

import argparse
import hashlib
import random
import shutil
from collections import defaultdict
from pathlib import Path

TARGET_NAMES = ("person", "hardhat", "safety-vest", "gloves", "safety-boots")


def read_names(path: Path) -> list[str]:
    names: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            _, value = line.split(":", 1)
            names.append(value.strip().strip("'\""))
        else:
            names.append(line)
    return names


def canonical(name: str) -> str | None:
    key = name.lower().replace("_", "-").replace(" ", "-")
    aliases = {
        "person": "person", "human": "person", "worker": "person",
        "helmet": "hardhat", "hard-hat": "hardhat", "hardhat": "hardhat",
        "vest": "safety-vest", "safety-vest": "safety-vest", "safetyvest": "safety-vest",
        "glove": "gloves", "gloves": "gloves", "hand-gloves": "gloves",
        "boot": "safety-boots", "boots": "safety-boots", "safety-boot": "safety-boots",
        "safety-boots": "safety-boots",
    }
    return aliases.get(key)


def image_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"})


def split_groups(groups: list[str], seed: int) -> dict[str, str]:
    rng = random.Random(seed)  # nosec B311: deterministic split, not cryptography
    shuffled = list(dict.fromkeys(groups))
    rng.shuffle(shuffled)
    n = len(shuffled)
    train_end = max(1, round(n * 0.70)) if n else 0
    val_end = min(n, train_end + max(1, round(n * 0.15))) if n else 0
    return {group: ("train" if i < train_end else "val" if i < val_end else "test")
            for i, group in enumerate(shuffled)}


def prepare(input_root: Path, output_root: Path, names_path: Path,
            seed: int = 42) -> dict[str, int]:
    names = read_names(names_path)
    mapping = {index: canonical(name) for index, name in enumerate(names)}
    unknown = [name for name in names if canonical(name) is None]
    if unknown:
        print(f"Ignoring source classes: {', '.join(unknown)}")
    images = image_files(input_root / "images")
    for split in ("train", "val", "test"):
        (output_root / "images" / split).mkdir(parents=True, exist_ok=True)
        (output_root / "labels" / split).mkdir(parents=True, exist_ok=True)
    groups = {p.stem.split("__", 1)[0] for p in images}
    assignments = split_groups(sorted(groups), seed)
    counts: defaultdict[str, int] = defaultdict(int)
    for image in images:
        relative_stem = image.relative_to(input_root / "images").with_suffix("")
        label = input_root / "labels" / relative_stem.with_suffix(".txt")
        if not label.is_file():
            raise ValueError(f"Missing label for image: {image}")
        split = assignments[image.stem.split("__", 1)[0]]
        target_image = output_root / "images" / split / image.name
        target_label = output_root / "labels" / split / f"{image.stem}.txt"
        target_image.parent.mkdir(parents=True, exist_ok=True)
        target_label.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(image, target_image)
        output_lines: list[str] = []
        for line in label.read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) != 5:
                raise ValueError(f"Invalid YOLO label: {label}")
            source_id = int(fields[0])
            target_name = mapping.get(source_id)
            if target_name is None:
                continue
            target_id = TARGET_NAMES.index(target_name)
            output_lines.append(" ".join([str(target_id), *fields[1:]]))
        target_label.write_text("\n".join(output_lines) + ("\n" if output_lines else ""), encoding="utf-8")
        counts[split] += 1
    (output_root / "source.sha256").write_text(
        "\n".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in images),
        encoding="utf-8",
    )
    return dict(counts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--names", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(prepare(args.input, args.output, args.names, args.seed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
