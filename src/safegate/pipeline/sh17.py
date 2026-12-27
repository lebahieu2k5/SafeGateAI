"""Prepare SH17's published splits without copying its images."""

from __future__ import annotations

import csv
import math
import random
from collections import Counter
from itertools import zip_longest
from pathlib import Path
from typing import Any

import yaml

from safegate.pipeline.cloud_artifacts import (
    FOUR_CLASS_PPE_NAMES,
    LEGACY_PPE_NAMES,
    ORIGINAL_PPE_NAMES,
    digest,
)
from scripts.map_classes import build_mapping, load_yaml, target_names

SPLITS = ("train", "val")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
Box = tuple[float, float, float, float]


def split_file(root: Path, split: str) -> Path:
    for folder in (root, root / "data"):
        candidate = folder / f"{split}_files.txt"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Thiếu {split}_files.txt trong SH17")


def find_dataset(mount: Path, slug: str) -> Path:
    candidates = set()
    for path in mount.rglob("train_files.txt"):
        for root in (path.parent, path.parent.parent):
            if not root.is_relative_to(mount) or not any(
                slug.casefold() in part.casefold() for part in root.relative_to(mount).parts
            ):
                continue
            if any((root / sub).is_dir() for sub in ("images", "data/images")):
                candidates.add(root)
                break
    if len(candidates) != 1:
        raise ValueError(f"Cần đúng một bộ SH17 có file list và images, tìm thấy {len(candidates)}")
    return candidates.pop()


def source_config(root: Path, class_map: Path, hands: bool) -> dict[str, Any]:
    config = load_yaml(class_map)
    for folder in (root, root / "data"):
        source_yaml = folder / "sh17.yaml"
        if source_yaml.is_file():
            names = load_yaml(source_yaml)["names"]
            config["source"]["names"] = dict(enumerate(names)) if isinstance(names, list) else names
            print(f"Class ID theo {source_yaml.name} đi kèm bộ dữ liệu")
            break
    else:
        print("SH17 thiếu sh17.yaml trong bản attach, dùng mapping nguồn đã đối chiếu YAML tác giả")
    config["target"]["optional"]["hands"] = hands
    source_names = list(config["source"]["names"].values())
    if not {"person", "head", "helmet", "gloves", "safety-vest"}.issubset(source_names):
        raise ValueError("sh17.yaml thiếu lớp PPE bắt buộc")
    return config


def locate(root: Path, stem: str, index: dict[str, Path]) -> Path:
    file = index.get(stem.casefold())
    if file is None or not file.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Thiếu tệp SH17 hoặc đường dẫn rời dataset: {stem}")
    return file


def index_files(root: Path, folders: tuple[str, ...], suffixes: set[str]) -> dict[str, Path]:
    index: dict[str, Path] = {}
    for folder in folders:
        for path in sorted((root / folder).rglob("*")):
            if path.suffix.lower() in suffixes and path.is_file():
                key = path.stem.casefold()
                if key in index:
                    raise ValueError(f"Tên tệp SH17 trùng: {path.name}")
                index[key] = path
    return index


def listed_images(root: Path) -> dict[str, list[Path]]:
    index = index_files(root, ("images", "data/images"), IMAGE_SUFFIXES)
    splits: dict[str, list[Path]] = {}
    seen = set()
    for split in SPLITS:
        rows = split_file(root, split).read_text(encoding="utf-8-sig").splitlines()
        paths = []
        for row in rows:
            item = row.strip().replace("\\", "/")
            if not item or item.startswith("#"):
                continue
            path = locate(root, Path(item).stem, index)
            key = path.name.casefold()
            if key in seen:
                raise ValueError(f"Tên ảnh xuất hiện nhiều lần trong file list: {path.name}")
            seen.add(key)
            paths.append(path)
        if not paths:
            raise ValueError(f"Tập {split} rỗng")
        splits[split] = paths
    return splits


def link_image(source: Path, target: Path) -> None:
    try:
        target.symlink_to(source.resolve())
    except OSError:
        try:
            target.hardlink_to(source)
        except OSError as exc:
            raise RuntimeError("Không tạo được symlink/hard link cho ảnh SH17") from exc


def read_boxes(label: Path, mapping: dict[int, str | None]) -> list[tuple[str | None, Box]]:
    boxes = []
    for number, line in enumerate(label.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            cls, x, y, w, h = line.split()
            box = (float(x), float(y), float(w), float(h))
            name = mapping[int(cls)]
            if (any(not math.isfinite(value) or not 0 <= value <= 1 for value in box)
                    or min(box[2:]) == 0):
                raise ValueError
        except (ValueError, KeyError) as exc:
            raise ValueError(f"Nhãn YOLO sai tại {label.name}:{number}") from exc
        boxes.append((name, box))
    return boxes


def helmet_head_overlap(helmet: Box, head: Box) -> float:
    hx, hy, hw, hh = helmet
    x, y, w, h = head
    width = min(hx + hw / 2, x + w / 2) - max(hx - hw / 2, x - w / 2)
    height = min(hy + hh / 2, y + h / 2) - max(hy - hh / 2, y - h / 2)
    return min(1.0, max(0.0, width) * max(0.0, height) / (hw * hh))


def csv_rows(path: Path, fields: tuple[str, ...], rows: list[tuple[Any, ...]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def prepare_sh17(root: Path, stage: Path, stats: Path, class_map: Path, *, seed: int,
                 hands: bool = False, limit: int | None = None,
                 synthetic: bool = False, focus_ppe: bool = False) -> tuple[Path, list[str]]:
    config = source_config(root, class_map, hands)
    names = target_names(config)
    target_ids = {name: index for index, name in enumerate(names)}
    mapping = build_mapping(config)
    splits = listed_images(root)
    rng = random.Random(seed)  # nosec B311
    sample = {split: rng.sample(paths, min(128, len(paths))) for split, paths in splits.items()}
    sampled_hashes = {split: Counter(digest(path) for path in paths)
                      for split, paths in sample.items()}
    train_hashes, val_hashes = (sampled_hashes[split] for split in SPLITS)
    matches = sum(count * val_hashes[sha] for sha, count in train_hashes.items())
    print(f"SHA-256 mẫu train/val: {len(sample['train'])}/{len(sample['val'])}, cặp trùng: {matches}")
    if matches:
        raise ValueError("Mẫu train/val SH17 có ảnh trùng nội dung")

    label_index = index_files(root, ("labels", "data/labels"), {".txt"})
    stats.mkdir(parents=True, exist_ok=True)
    counts: Counter[tuple[str, str, str]] = Counter()
    selected_counts: dict[str, int] = {}
    pair_rows: list[tuple[Any, ...]] = []
    eligible_images = 0
    instances = 0
    for split, paths in splits.items():
        imgs = stage / "images" / split
        labels = stage / "labels" / split
        imgs.mkdir(parents=True, exist_ok=True)
        labels.mkdir(parents=True, exist_ok=True)
        shuffled = rng.sample(paths, len(paths))
        records = {}
        for image in shuffled:
            pairs = read_boxes(locate(root, image.stem, label_index), mapping)
            records[image] = pairs
            instances += len(pairs)
            heads = [box for name, box in pairs if name == "head"]
            helmets = [box for name, box in pairs if name == "hardhat"]
            if heads and helmets and eligible_images < 60:
                eligible_images += 1
                for helmet_id, helmet in enumerate(helmets):
                    overlap = max(helmet_head_overlap(helmet, head) for head in heads)
                    pair_rows.append((split, image.name, helmet_id, overlap,
                                      overlap > 0, overlap >= 1 - 1e-9))
        selected = shuffled if limit is None else shuffled[:limit]
        if split == "train" and limit is not None and focus_ppe:
            selected = ppe_training_sample(records, limit)
        selected_counts[split] = len(selected)
        for image in selected:
            pairs = records[image]
            link_image(image, imgs / image.name)
            lines = []
            for name, box in pairs:
                if name is None:
                    continue
                area = box[2] * box[3]
                area_bin = "lt_1pct" if area < .01 else "lt_5pct" if area < .05 else "ge_5pct"
                counts[split, name, area_bin] += 1
                lines.append(" ".join((str(target_ids[name]), *(str(value) for value in box))))
            (labels / f"{image.stem}.txt").write_text(
                "".join(f"{line}\n" for line in lines), encoding="utf-8"
            )

    observed = (sum(map(len, splits.values())), instances, len(mapping))
    if observed != (8099, 75994, 17):
        print(f"CẢNH BÁO SH17: ảnh/instances/lớp đo được {observed}, khác thống kê tác giả")
    if eligible_images < 30:
        print(f"CẢNH BÁO: chỉ có {eligible_images} ảnh có cả head và helmet cho thống kê")
    csv_rows(stats / "dataset_stats.csv", ("split", "images", "class_name", "area_bin", "instances"),
             [(split, selected_counts[split], name, area, counts[split, name, area])
              for split in SPLITS for name in names for area in ("lt_1pct", "lt_5pct", "ge_5pct")])
    csv_rows(stats / "helmet_head_stats.csv",
             ("split", "image", "helmet_id", "helmet_area_in_best_head", "overlaps", "contained"),
             pair_rows)
    if synthetic:
        (stats / "WARNING.txt").write_text("SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO\n", encoding="utf-8")
    data_yaml = stage / "data.yaml"
    data_yaml.write_text(yaml.safe_dump({
        "path": stage.as_posix(), "train": "images/train", "val": "images/val", "names": names,
    }), encoding="utf-8")
    return data_yaml, names


def ppe_training_sample(records: dict[Path, list[tuple[str | None, Box]]], limit: int) -> list[Path]:
    """Reserve up to three quarters of a sample for helmet and vest examples."""
    by_class = {
        kind: [image for image, pairs in records.items() if any(name == kind for name, _ in pairs)]
        for kind in ("safety-vest", "hardhat")
    }
    selected: dict[Path, None] = {}
    quota = min(limit, len(records)) * 3 // 4
    if quota:
        for pair in zip_longest(*by_class.values()):
            for image in pair:
                if image is not None and len(selected) < quota:
                    selected[image] = None
            if len(selected) == quota:
                break
    for image in records:
        if len(selected) >= limit:
            break
        selected[image] = None
    return list(selected)


def prepare_legacy_ppe(root: Path, stage: Path, stats: Path, *, seed: int,
                       limit: int, keep_ids: bool = False, repeat_vests: int = 0) -> tuple[Path, list[str]]:
    ppe_names = ORIGINAL_PPE_NAMES[8:] if keep_ids else LEGACY_PPE_NAMES
    names = list(ORIGINAL_PPE_NAMES if keep_ids else LEGACY_PPE_NAMES)
    source = load_yaml(root / "data.yaml")["names"]
    if list(source) != list(ORIGINAL_PPE_NAMES):
        raise ValueError("Unexpected legacy PPE class IDs")
    mapping = dict.fromkeys(range(len(source)))
    mapping.update(dict(enumerate(ppe_names, start=8)))
    rng = random.Random(seed)  # nosec B311
    train_hashes: set[str] = set()
    rows: list[tuple[str, int, str, int]] = []
    for split, folder in (("train", "train"), ("val", "valid")):
        images = root / folder / "images"
        labels = root / folder / "labels"
        paths = sorted(p for p in images.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
        rng.shuffle(paths)
        records = {p: read_boxes(labels / f"{p.stem}.txt", mapping) for p in paths}
        selected = ppe_training_sample(records, limit) if split == "train" else paths[:limit]
        out_images = stage / "images" / split
        out_labels = stage / "labels" / split
        out_images.mkdir(parents=True)
        out_labels.mkdir(parents=True)
        counts: Counter[str] = Counter()
        for image in selected:
            sha = digest(image)
            if split == "train":
                train_hashes.add(sha)
            elif sha in train_hashes:
                raise ValueError("Legacy PPE image overlaps train and validation")
            link_image(image, out_images / image.name)
            pairs = [(name, box) for name, box in records[image] if name is not None]
            counts.update(name for name, _ in pairs)
            (out_labels / f"{image.stem}.txt").write_text("".join(
                " ".join((str(names.index(name)), *(str(value) for value in box))) + "\n"
                for name, box in pairs
            ), encoding="utf-8")
        if not all(counts[name] for name in ppe_names):
            raise ValueError(f"Legacy PPE {split} requires both helmet and vest examples")
        rows.extend((split, len(selected), name, counts[name]) for name in ppe_names)
        if split == "train" and repeat_vests:
            vest = ppe_names[1]
            areas = {image: min(box[2] * box[3] for name, box in records[image] if name == vest)
                     for image in selected if any(name == vest for name, _ in records[image])}
            repeated = sorted(areas, key=areas.__getitem__)[:repeat_vests]
            repeats: Counter[str] = Counter()
            for image in repeated:
                target = f"vest_repeat_{image.stem}"
                link_image(image, out_images / f"{target}{image.suffix}")
                label = out_labels / f"{image.stem}.txt"
                (out_labels / f"{target}.txt").write_bytes(label.read_bytes())
                repeats.update(name for name, _ in records[image] if name is not None)
            rows.extend(("train_repeat", len(repeated), name, repeats[name]) for name in ppe_names)
    csv_rows(stats / "dataset_stats.csv", ("split", "images", "class_name", "instances"), rows)
    data = stage / "data.yaml"
    data.write_text(yaml.safe_dump({
        "path": stage.as_posix(), "train": "images/train", "val": "images/val", "names": names,
    }), encoding="utf-8")
    return data, names


def prepare_four_class_ppe(root: Path, stage: Path, stats: Path, *, seed: int,
                           limit: int) -> tuple[Path, list[str]]:
    names = list(FOUR_CLASS_PPE_NAMES)
    if load_yaml(root / "data.yaml")["names"] != names:
        raise ValueError("Unexpected four-class PPE label order")
    rng = random.Random(seed)  # nosec B311
    training: set[str] = set()
    stats_rows: list[tuple[str, int, str, int]] = []
    for split in SPLITS:
        images = sorted(p for p in (root / "images" / split).iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
        labels = root / "labels" / split
        parsed = {p: read_boxes(labels / f"{p.stem}.txt", dict(enumerate(names))) for p in images}
        if split == "train":
            rng.shuffle(images)
            priority = [p for p in images if any(name in {"no_helmet", "vest"} and w * h <= .025
                                               for name, (_, _, w, h) in parsed[p])]
            images = list(dict.fromkeys([*priority[:limit // 3], *images]))[:limit]
        out_images = stage / "images" / split
        out_labels = stage / "labels" / split
        out_images.mkdir(parents=True)
        out_labels.mkdir(parents=True)
        counts: Counter[str] = Counter()
        for image in images:
            sha = digest(image)
            if split == "train":
                training.add(sha)
            elif sha in training:
                raise ValueError("Four-class image overlaps train and validation")
            link_image(image, out_images / image.name)
            label = f"{image.stem}.txt"
            (out_labels / label).write_bytes((labels / label).read_bytes())
            counts.update(name for name, _ in parsed[image] if name is not None)
        if not all(counts[name] for name in names):
            raise ValueError(f"Missing PPE class in {split}")
        stats_rows.extend((split, len(images), name, counts[name]) for name in names)
    csv_rows(stats / "dataset_stats.csv", ("split", "images", "class_name", "instances"), stats_rows)
    data = stage / "data.yaml"
    data.write_text(yaml.safe_dump({"path": stage.as_posix(), "train": "images/train",
                                    "val": "images/val", "names": names}), encoding="utf-8")
    return data, names
