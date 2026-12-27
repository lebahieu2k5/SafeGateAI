from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any

from .common import SYNTHETIC_WARNING, gold_hashes


def validate_manifest(manifest: Path, config: dict[str, Any], report: Path, *,
                      synthetic: bool = False) -> dict[str, Any]:
    with manifest.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    reserved = gold_hashes(rows)
    threshold = config.get("validation", {})
    classes: Counter[int] = Counter()
    train_classes: Counter[int] = Counter()
    allowed = threshold.get("allowed_class_ids")
    min_area = threshold.get("min_box_area", 0)
    corrupt = 0
    missing = 0
    train_images = 0
    gold_overlap = 0
    try:
        import cv2
    except ImportError:
        cv2 = None  # type: ignore[assignment]
    for row in rows:
        from_train_pool = row["split"] == "train_pool"
        overlaps_gold = from_train_pool and row.get("sha256", "") in reserved
        gold_overlap += overlaps_gold
        label = Path(row["label_path"]) if row["label_path"] else None
        if label is None or not label.exists():
            missing += 1; continue
        eligible_for_training = from_train_pool and not overlaps_gold
        train_images += eligible_for_training
        for line in label.read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) != 5:
                corrupt += 1; continue
            try:
                class_id = int(fields[0])
                x, y, w, h = map(float, fields[1:])
                invalid_class = (class_id not in allowed if allowed is not None
                                 else not 0 <= class_id < 100)
                # Allow only rounding error at a normalized image boundary.
                if (invalid_class or not (0 < w <= 1 and 0 < h <= 1 and w * h >= min_area)
                        or not (0 <= x <= 1 and 0 <= y <= 1)
                        or not (-1e-6 <= x - w / 2 <= x + w / 2 <= 1 + 1e-6
                                and -1e-6 <= y - h / 2 <= y + h / 2 <= 1 + 1e-6)):
                    corrupt += 1
                else:
                    classes[class_id] += 1
                    if eligible_for_training:
                        train_classes[class_id] += 1
            except ValueError:
                corrupt += 1
        if cv2 is not None and cv2.imread(row["path"]) is None:
            corrupt += 1
    gold_images = sum(row["split"] == "gold" for row in rows)
    gates = {"train_images": train_images >= threshold.get("min_train_images", 300),
             "gold_images": gold_images >= threshold.get("min_gold_images", 100),
             "corrupt_ratio": corrupt / max(1, len(rows)) < threshold.get("max_corrupt_ratio", .05),
             "missing_labels": missing == 0, "gold_overlap": gold_overlap == 0}
    if "min_labels_per_class" in threshold:
        required_ids = allowed if allowed is not None else train_classes
        rarest_count = min((train_classes[class_id] for class_id in required_ids), default=0)
        gates["labels_per_class"] = rarest_count >= threshold["min_labels_per_class"]
    result = {"images": len(rows), "train_images": train_images, "gold_images": gold_images,
              "class_counts": dict(classes), "corrupt": corrupt, "missing_labels": missing,
              "gold_overlap": gold_overlap,
              "gates": gates, "passed": all(gates.values())}
    report.parent.mkdir(parents=True, exist_ok=True)
    banner = SYNTHETIC_WARNING + "\n\n" if synthetic else ""
    report.write_text("# Dataset validation\n\n" + banner + str(result), encoding="utf-8")
    return result
