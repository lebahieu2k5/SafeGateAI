"""Map SH17 YOLO labels into the SafeGate project classes.

The source dataset is read-only. The output is intended for Kaggle's
``/kaggle/working`` directory. Images are symlinked when possible, then
hard-linked, then copied as a last resort. ``shoes`` is deliberately not
mapped to ``safety-boots``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_SOURCE_NAMES = {
    0: "person", 1: "ear", 2: "ear-mufs", 3: "face",
    4: "face-guard", 5: "face-mask", 6: "foot", 7: "tool",
    8: "glasses", 9: "gloves", 10: "helmet", 11: "hands",
    12: "head", 13: "medical-suit", 14: "shoes", 15: "safety-suit",
    16: "safety-vest",
}
TARGET_NAMES = ("person", "head", "hardhat", "safety-vest", "gloves", "hands")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("Install PyYAML in Kaggle: pip install -q PyYAML") from exc
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"Expected YAML mapping: {path}")
    return value


def source_names(config: dict[str, Any]) -> dict[int, str]:
    raw = config.get("source", {}).get("names", DEFAULT_SOURCE_NAMES)
    return {int(key): str(value) for key, value in raw.items()}


def target_names(config: dict[str, Any]) -> list[str]:
    raw = config["target"]["names"]
    enabled = set(config["target"].get("enabled", []))
    if bool(config["target"].get("optional", {}).get("hands", False)):
        enabled.add("hands")
    ordered = [str(raw[key]) for key in sorted(raw, key=lambda item: int(item))]
    return [name for name in ordered if name in enabled]


def build_mapping(config: dict[str, Any]) -> dict[int, str | None]:
    names = source_names(config)
    enabled = set(target_names(config))
    aliases = {"helmet": "hardhat", "safety-vest": "safety-vest"}
    return {
        source_id: (aliases.get(name, name) if aliases.get(name, name) in enabled else None)
        for source_id, name in names.items()
    }


def read_split_file(dataset_root: Path, split: str) -> list[Path]:
    candidates = [dataset_root / f"{split}_files.txt", dataset_root / "data" / f"{split}_files.txt"]
    file_list = next((path for path in candidates if path.is_file()), None)
    if file_list is None:
        raise FileNotFoundError(
            f"Missing {split}_files.txt. Checked: {', '.join(map(str, candidates))}"
        )
    return [Path(line.strip()) for line in file_list.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def resolve_image(dataset_root: Path, listed: Path) -> Path:
    candidates = [
        dataset_root / listed,
        dataset_root / "images" / listed.name,
        dataset_root / "data" / "images" / listed.name,
    ]
    image = next((path for path in candidates if path.is_file()), None)
    if image is None:
        raise FileNotFoundError(f"Image from split list not found: {listed}")
    return image


def resolve_label(dataset_root: Path, image: Path) -> Path:
    relative = image.relative_to(dataset_root) if image.is_relative_to(dataset_root) else Path(image.name)
    candidates = [
        dataset_root / "labels" / relative.with_suffix(".txt"),
        dataset_root / "labels" / image.name.replace(image.suffix, ".txt"),
        image.with_suffix(".txt"),
    ]
    label = next((path for path in candidates if path.is_file()), None)
    if label is None:
        raise FileNotFoundError(f"Label not found for image: {image}")
    return label


def link_or_copy(source: Path, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    for operation, action in (
        ("symlink", lambda: target.symlink_to(source.resolve())),
        ("hardlink", lambda: target.hardlink_to(source)),
        ("copy", lambda: shutil.copy2(source, target)),
    ):
        try:
            action()
            return operation
        except (OSError, NotImplementedError):
            if target.exists() or target.is_symlink():
                target.unlink()
    raise OSError(f"Cannot materialize output image: {target}")


def map_dataset(dataset_root: Path, output_root: Path, class_map: Path,
                enable_hands: bool = False) -> dict[str, Any]:
    config = load_yaml(class_map)
    if enable_hands:
        config["target"]["optional"]["hands"] = True
    mapping = build_mapping(config)
    target = target_names(config)
    target_ids = {name: index for index, name in enumerate(target)}
    stats: Counter[str] = Counter()
    image_modes: Counter[str] = Counter()
    output_root.mkdir(parents=True, exist_ok=True)
    split_counts: dict[str, int] = {}

    for split in ("train", "val"):
        entries = read_split_file(dataset_root, split)
        split_counts[split] = len(entries)
        for listed in entries:
            source_image = resolve_image(dataset_root, listed)
            source_label = resolve_label(dataset_root, source_image)
            output_image = output_root / "images" / split / source_image.name
            output_label = output_root / "labels" / split / f"{source_image.stem}.txt"
            image_modes[link_or_copy(source_image, output_image)] += 1
            output_label.parent.mkdir(parents=True, exist_ok=True)
            mapped_lines: list[str] = []
            for line_number, line in enumerate(source_label.read_text(encoding="utf-8").splitlines(), 1):
                fields = line.split()
                if len(fields) != 5:
                    raise ValueError(f"Invalid YOLO label {source_label}:{line_number}")
                source_id = int(fields[0])
                name = mapping.get(source_id)
                if name is None:
                    continue
                mapped_lines.append(" ".join([str(target_ids[name]), *fields[1:]]))
                stats[name] += 1
            output_label.write_text("\n".join(mapped_lines) + ("\n" if mapped_lines else ""), encoding="utf-8")

    data_yaml = output_root / "data.yaml"
    data_yaml.write_text(
        "path: " + str(output_root).replace("\\", "/") + "\n"
        "train: images/train\nval: images/val\n"
        "names:\n" + "\n".join(f"  {index}: {name}" for index, name in enumerate(target)),
        encoding="utf-8",
    )
    with (output_root / "dataset_stats.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["split", "images", "instances", "class", "source"])
        writer.writeheader()
        for split, count in split_counts.items():
            for name in target:
                writer.writerow({"split": split, "images": count, "instances": stats[name],
                                 "class": name, "source": "SH17 mapped label"})
    (output_root / "mapping_sha256.txt").write_text(
        hashlib.sha256(class_map.read_bytes()).hexdigest() + "  " + class_map.name + "\n",
        encoding="utf-8",
    )
    return {"splits": split_counts, "instances": dict(stats), "image_modes": dict(image_modes),
            "target_names": target, "output": str(output_root)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--class-map", type=Path, default=Path("configs/class_map.yaml"))
    parser.add_argument("--enable-hands", action="store_true")
    args = parser.parse_args()
    print(map_dataset(args.dataset_root, args.output_root, args.class_map, args.enable_hands))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
