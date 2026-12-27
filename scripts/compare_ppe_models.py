"""Compare two verified four-class checkpoints on one fixed YOLO validation manifest."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter
from typing import Any

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.pipeline.cloud_artifacts import FOUR_CLASS_PPE_NAMES, digest

THRESHOLDS = (.25, .35, .45, .50, .60)
NAMES = dict(enumerate(FOUR_CLASS_PPE_NAMES))


def iou(a: Box, b: Box) -> float:
    overlap = a.area * a.intersection_over_area(b)
    union = a.area + b.area - overlap
    return overlap / union if union > 0 else 0.


def match(predict: list[Detection], expected: list[Detection], threshold: float) -> Counter[str]:
    remaining = list(expected)
    matched: Counter[str] = Counter()
    for detection in sorted(predict, key=lambda item: item.confidence, reverse=True):
        choices = ((iou(detection.box, label.box), index) for index, label in enumerate(remaining)
                   if detection.label == label.label)
        score, index = max(choices, default=(0., -1))
        if score >= threshold:
            matched[detection.label] += 1
            remaining.pop(index)
    return matched


def read_labels(path: Path, width: int, height: int) -> list[Detection]:
    labels = []
    for row in path.read_text(encoding="utf-8").splitlines():
        if row.strip():
            cls, x, y, w, h = map(float, row.split())
            labels.append(Detection(NAMES[int(cls)], Box((x - w / 2) * width, (y - h / 2) * height,
                                                         (x + w / 2) * width, (y + h / 2) * height)))
    return labels


def predict(model: Any, frame: Any) -> list[Detection]:
    result = model.predict(frame, imgsz=(640, 640), conf=.25, iou=.50, rect=False, device="cpu", verbose=False)[0]
    return [Detection(NAMES[int(cls)], Box(*coords), score) for cls, coords, score in
            zip(result.boxes.cls.tolist(), result.boxes.xyxy.tolist(), result.boxes.conf.tolist(), strict=True)]


def main() -> None:
    import cv2
    import torch
    from ultralytics import YOLO

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True, help="One image filename per line from images/val")
    parser.add_argument("--model", nargs=2, action="append", required=True, metavar=("PATH", "SHA256"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    filenames = args.manifest.read_text(encoding="utf-8-sig").splitlines()
    if not filenames or len(filenames) != len(set(filenames)) or any(Path(name).name != name for name in filenames):
        parser.error("Expected unique image filenames in the validation manifest.")
    torch.set_num_threads(2)
    samples = []
    totals: Counter[str] = Counter()
    for name in filenames:
        image = cv2.imread(str(args.dataset / "images" / "val" / name))
        if image is None:
            raise ValueError(f"Could not read validation image {name}")
        labels = read_labels(args.dataset / "labels" / "val" / Path(name).with_suffix(".txt"), *image.shape[1::-1])
        totals.update(item.label for item in labels)
        samples.append((image, labels))

    outputs = {}
    reference: list[list[Detection]] | None = None
    for filename, checksum in args.model:
        weights = Path(filename)
        if digest(weights) != checksum.lower():
            raise ValueError(f"SHA-256 mismatch for {weights}")
        model = YOLO(str(weights), task="detect")
        if model.names != NAMES:
            raise ValueError(f"Unexpected class mapping for {weights}")
        predict(model, samples[0][0])
        predictions = [predict(model, image) for image, _ in samples]
        results = {}
        for threshold in THRESHOLDS:
            hits: Counter[str] = Counter()
            count: Counter[str] = Counter()
            for boxes, (_, labels) in zip(predictions, samples, strict=True):
                selected = [item for item in boxes if item.confidence >= threshold]
                count.update(item.label for item in selected)
                hits.update(match(selected, labels, .50))
            results[threshold] = {
                name: {"tp": hits[name], "fp": count[name] - hits[name], "fn": totals[name] - hits[name],
                       "detections": count[name], "precision": hits[name] / max(1, count[name]),
                       "recall": hits[name] / max(1, totals[name])} for name in NAMES.values()
            }
        timings = []
        timed_samples = samples[:min(5, len(samples))]
        for _ in range(5):
            start = perf_counter()
            for image, _ in timed_samples:
                predict(model, image)
            timings.append(1000 * (perf_counter() - start) / len(timed_samples))
        report = {"sha256": checksum, "thresholds": results, "mean_ms": mean(timings), "sd_ms": stdev(timings),
                  "timed_images": [filenames[i] for i in range(len(timed_samples))], "samples_ms": timings}
        if reference is None:
            reference = predictions
        else:
            pairs: Counter[str] = Counter()
            for boxes, baseline in zip(predictions, reference, strict=True):
                pairs.update(match(boxes, baseline, .90))
            report["matching_first_model_iou90"] = dict(pairs)
        outputs[filename] = report
        print(weights.name, len(samples), round(mean(timings), 2), round(stdev(timings), 2), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"images": filenames, "targets": dict(totals), "models": outputs}, indent=2),
                           encoding="utf-8")


if __name__ == "__main__":
    main()
