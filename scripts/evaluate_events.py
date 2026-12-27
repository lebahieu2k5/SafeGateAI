"""Evaluate event-level predictions from a CSV against manual ground truth."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("docs/results/event_metrics.csv"))
    args = parser.parse_args()
    with args.ground_truth.open(encoding="utf-8") as stream:
        truth = {row["event_id"]: row for row in csv.DictReader(stream)}
    with args.predictions.open(encoding="utf-8") as stream:
        pred = {row["event_id"]: row for row in csv.DictReader(stream)}
    tp = fp = fn = tn = 0
    for event_id, expected in truth.items():
        actual = pred.get(event_id)
        expected_bad = expected["violation"].lower() == "true"
        actual_bad = bool(actual and actual["violation"].lower() == "true")
        if expected_bad and actual_bad:
            tp += 1
        elif expected_bad and not actual_bad:
            fn += 1
        elif not expected_bad and actual_bad:
            fp += 1
        elif not expected_bad:
            tn += 1
    evaluated_fp = fp
    for event_id, actual in pred.items():
        if event_id not in truth and actual["violation"].lower() == "true":
            fp += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    negatives = evaluated_fp + tn
    metrics = {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall,
               "f1": f1, "tn": tn, "false_alarm_rate": evaluated_fp / negatives if negatives else None}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(metrics))
        writer.writeheader()
        writer.writerow(metrics)
    print(metrics)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
