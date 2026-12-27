"""Import verified private Kaggle output and evaluate the unchanged local gold set."""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import os
import shutil
import statistics
import subprocess  # nosec B404
import sys
import tempfile
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from safegate.pipeline.cloud_artifacts import (
    FOUR_CLASS_PPE_NAMES,
    KAGGLE_MODELS,
    LEGACY_PPE_NAMES,
    MAX_BYTES,
    ORIGINAL_PPE_NAMES,
    atomic_json,
    digest,
    extract_archive,
    redact,
    safe_member,
    verify_results,
)
from safegate.pipeline.sh17 import IMAGE_SUFFIXES, csv_rows, read_boxes


def claimed_run(root: Path, run_id: str) -> dict[str, Any]:
    state = json.loads((root / "data/pipeline_state.json").read_text(encoding="utf-8"))
    for jobs in state.get("kaggle", {}).values():
        for job in jobs:
            if job.get("run_id") == run_id and job.get("status") in {"complete", "imported"}:
                return job["plan"]
    raise ValueError("Chỉ nhận trọng số từ phiên private đã ghi nhận là complete")


def expected_names(root: Path, hands: bool) -> list[str]:
    mapping = yaml.safe_load((root / "configs/class_map.yaml").read_text(encoding="utf-8"))
    target = mapping["target"]
    enabled = set(target["enabled"])
    if hands:
        enabled.add("hands")
    return [name for _, name in sorted((int(key), name) for key, name in target["names"].items())
            if name in enabled]


def verify_run(source: Path, root: Path, run_id: str) -> dict[str, Any]:
    plan = claimed_run(root, run_id)
    manifest = verify_results(source)
    if any(manifest.get(key) != plan[key] for key in (
        "run_id", "kernel", "commit", "training_hash", "experiments", "seed",
        "dataset", "synthetic", "smoke", "hands",
    )):
        raise ValueError("Manifest không khớp phiên private đã gửi")
    if manifest.get("legacy_ppe") != plan.get("legacy_ppe"):
        raise ValueError("Nguồn PPE cũ không khớp phiên đã gửi")
    if any(manifest.get(key) != plan.get(key) for key in (
        "initial_run", "initial_kernel", "initial_hash", "seed_weights", "repeat_vests", "preserve_seed_head",
        "four_class",
    )):
        raise ValueError("Checkpoint fine-tune không khớp phiên đã gửi")
    names = list(LEGACY_PPE_NAMES) if plan.get("legacy_ppe") else expected_names(root, plan["hands"])
    if plan.get("seed_weights"):
        names = list(ORIGINAL_PPE_NAMES)
    if plan.get("four_class"):
        names = list(FOUR_CLASS_PPE_NAMES)
    if manifest.get("classes") != names:
        raise ValueError("Thứ tự lớp trong manifest không khớp configs/class_map.yaml")
    if set(manifest["results"]) != set(plan["experiments"]):
        raise ValueError("Thiếu thí nghiệm trong manifest")
    if manifest.get("sample_limit") != plan.get("sample_limit"):
        raise ValueError("Giới hạn mẫu không khớp phiên đã gửi")
    if manifest.get("focus_ppe") != plan.get("focus_ppe"):
        raise ValueError("Chiến lược lấy mẫu PPE không khớp phiên đã gửi")
    for exp in plan["experiments"]:
        if exp not in KAGGLE_MODELS:
            raise ValueError("Mã thí nghiệm không hợp lệ")
        if exp == "E3" and manifest["results"][exp].get("model") != KAGGLE_MODELS[exp]:
            raise ValueError("Model của E3 không khớp kiến trúc YOLO26n")
        for name in ("best.pt", "last.pt", "best.onnx", "results.csv", "args.yaml", "metrics.json"):
            if not safe_member(source, f"{exp}/{name}").is_file():
                raise ValueError(f"Thiếu artifact {exp}/{name}")
    return manifest


def gold_images(gold: Path) -> list[Path]:
    return sorted(path for path in gold.rglob("*") if path.is_file()
                  and path.suffix.lower() in IMAGE_SUFFIXES)


def stage_gold(gold: Path, target: Path, names: list[str]) -> tuple[Path, list[Path]]:
    images = gold_images(gold)
    if sum(path.stat().st_size for path in images) > MAX_BYTES:
        raise ValueError("Gold vượt giới hạn staging cục bộ")
    if (gold / "data.yaml").is_file():
        raw = yaml.safe_load((gold / "data.yaml").read_text(encoding="utf-8"))["names"]
        labels = list(raw) if isinstance(raw, list) else [
            name for _, name in sorted((int(key), name) for key, name in raw.items())
        ]
        if labels != names:
            raise ValueError("Thứ tự lớp của gold không khớp model")
    target_images = target / "images"
    target_labels = target / "labels"
    target_images.mkdir(parents=True)
    target_labels.mkdir()
    staged = []
    for index, image in enumerate(images):
        relative = image.relative_to(gold)
        if relative.parts[0] == "images":
            relative = relative.relative_to("images")
        label = gold / "labels" / relative.with_suffix(".txt")
        if not label.is_file():
            label = image.with_suffix(".txt")
        if not label.is_file() or not all(
            path.resolve().is_relative_to(gold.resolve()) for path in (image, label)
        ):
            raise ValueError(f"Ảnh gold thiếu nhãn hoặc có liên kết ra ngoài: {image.name}")
        read_boxes(label, dict(enumerate(names)))
        image_out = target_images / f"{index:06d}{image.suffix.lower()}"
        shutil.copy2(image, image_out)
        shutil.copy2(label, target_labels / f"{index:06d}.txt")
        staged.append(image_out)
    data = target / "gold.yaml"
    data.write_text(yaml.safe_dump({
        "path": target.as_posix(), "train": "images", "val": "images",
        "test": "images", "names": names,
    }), encoding="utf-8")
    return data, staged


def passes_gold(map50: float, threshold: float) -> bool:
    return math.isfinite(map50) and threshold <= map50 <= 1


def evaluate_metrics(result: Any, names: list[str]) -> dict[str, Any]:
    box = result.box
    per_class = {}
    for index, class_id in enumerate(box.ap_class_index):
        per_class[names[int(class_id)]] = {
            "precision": float(box.p[index]), "recall": float(box.r[index]),
            "f1": float(box.f1[index]), "map50": float(box.ap50[index]),
            "map50_95": float(box.ap[index]),
        }
    return {"precision": float(box.mp), "recall": float(box.mr),
            "f1": float(box.f1.mean()) if len(box.f1) else 0.0,
            "map50": float(box.map50), "map50_95": float(box.map), "per_class": per_class}


def rank_errors(predictions: Iterable[Any], images: list[Path], names: list[str],
                export: Path) -> None:
    from safegate.core.geometry import Box

    def iou(a: Box, b: Box) -> float:
        intersection = a.area * a.intersection_over_area(b)
        union = a.area + b.area - intersection
        return intersection / union if union else 0.0

    ranking = []
    worst: list[tuple[int, str, Any]] = []
    for result, image in zip(predictions, images, strict=True):
        rows = read_boxes(image.parent.parent / "labels" / f"{image.stem}.txt",
                          dict(enumerate(names)))
        truth = []
        for category, (x, y, w, h) in rows:
            truth.append((category, Box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)))
        cols = result.boxes
        matches = 0
        preds = sorted(zip(cols.conf.tolist(), cols.cls.tolist(), cols.xyxyn.tolist(), strict=True),
                       reverse=True)
        for _, class_id, coord in preds:
            box = Box(*coord)
            candidates = [(iou(box, label), i) for i, (category, label) in enumerate(truth)
                          if category == names[int(class_id)]]
            if candidates:
                overlap, index = max(candidates)
                if overlap >= .5:
                    truth.pop(index)
                    matches += 1
        errors = len(preds) - matches + len(truth)
        ranking.append((errors, image.name, matches))
        if errors:
            worst.append((errors, image.name, result))
            worst.sort(key=lambda item: (-item[0], item[1]))
            del worst[5:]
    ranking.sort(key=lambda item: (-item[0], item[1]))
    export.mkdir(parents=True, exist_ok=True)
    csv_rows(export / "ranking.csv", ("errors", "image", "matches"), ranking)
    for _, filename, result in worst:
        result.save(filename=str(export / filename))


def benchmark(model: Any, sample: list[str], imgsz: int) -> dict[str, float]:
    options = {"device": "cpu", "imgsz": imgsz, "verbose": False}
    model.predict(sample[0], **options)
    durations = []
    for _ in range(3):
        for image in sample:
            started = time.perf_counter()
            model.predict(image, **options)
            durations.append(time.perf_counter() - started)
    return {"latency_ms_mean": 1000 * statistics.mean(durations),
            "latency_ms_stdev": 1000 * statistics.stdev(durations),
            "fps": len(durations) / sum(durations), "samples": len(durations)}


def evaluate_gold(source: Path, root: Path, manifest: dict[str, Any],
                  job_dir: Path) -> dict[str, Any]:
    import onnxruntime as ort
    import torch
    from ultralytics import YOLO, __version__

    if __version__ != manifest["runtime"]["ultralytics"]:
        raise ValueError("Phiên bản Ultralytics cục bộ phải khớp kernel để đánh giá")
    torch.set_num_threads(2)
    names = manifest["classes"]
    threshold = yaml.safe_load((root / "configs/pipeline.yaml").read_text(
        encoding="utf-8"))["validation"]["min_map50_for_integration"]
    with tempfile.TemporaryDirectory(dir=job_dir) as staging:
        data, images = stage_gold(root / "data/inbox/gold", Path(staging) / "gold", names)
        scores = {}
        for exp in manifest["experiments"]:
            folder = source / exp
            result_dir = root / "docs/results/error_analysis" / manifest["run_id"] / exp
            model = YOLO(str(folder / "best.pt"))
            if model.names != dict(enumerate(names)):
                raise ValueError(f"Lớp trong best.pt của {exp} không đúng")
            onnx = folder / "best.onnx"
            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            session = ort.InferenceSession(str(onnx), sess_options=options,
                                           providers=["CPUExecutionProvider"])
            metadata = session.get_modelmeta().custom_metadata_map
            if ast.literal_eval(metadata.get("names", "{}")) != dict(enumerate(names)):
                raise ValueError(f"Lớp trong ONNX của {exp} không đúng")
            del session
            summary = manifest["results"][exp]
            size = int(summary["imgsz"])
            evaluated = model.val(data=str(data), split="test", device="cpu", batch=1,
                                  imgsz=size, workers=0, plots=True, project=str(result_dir),
                                  name="gold", exist_ok=True)
            metrics = evaluate_metrics(evaluated, names)
            errors = model.predict([str(path) for path in images], imgsz=size, device="cpu",
                                   conf=.25, stream=True, verbose=False, batch=1)
            # Consume predictions in a bounded stream and save only the worst examples later.
            rank_errors(errors, images, names, result_dir / "worst")
            sample = [str(path) for path in images[:8]]
            benchmarks = {backend: benchmark(item, sample, size) for backend, item in (
                ("pytorch", model), ("onnx", YOLO(str(onnx), task="detect")),
            )}
            csv_rows(result_dir / "cpu_benchmark.csv",
                     ("backend", "latency_ms_mean", "latency_ms_stdev", "fps", "samples"),
                     [(backend, stats["latency_ms_mean"], stats["latency_ms_stdev"],
                       stats["fps"], stats["samples"]) for backend, stats in benchmarks.items()])
            metrics.update(gate_passed=passes_gold(metrics["map50"], threshold),
                           threshold=threshold, benchmark=benchmarks,
                           source=str(result_dir.relative_to(root)))
            atomic_json(result_dir / "metrics.json", metrics)
            scores[exp] = metrics
    return scores


def experiments_csv(path: Path, source: Path, manifest: dict[str, Any],
                    gold: dict[str, Any]) -> None:
    old = []
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as stream:
            old = [row for row in csv.DictReader(stream) if row["run_id"] != manifest["run_id"]]
    rows = []
    for exp in manifest["experiments"]:
        folder = source / exp
        result = manifest["results"][exp]
        arguments = yaml.safe_load((folder / "args.yaml").read_text(encoding="utf-8"))
        val_path = folder / "metrics.json"
        val = json.loads(val_path.read_text(encoding="utf-8"))
        local = gold.get(exp, {})
        rows.append({
            "run_id": manifest["run_id"], "experiment": exp, "model": result["model"], "platform": "kaggle",
            "seed": manifest["seed"], "commit": manifest["commit"],
            "hyperparameters": json.dumps({key: arguments.get(key) for key in (
                "imgsz", "epochs", "patience", "batch", "workers", "amp", "mosaic",
                "fliplr", "hsv_h", "hsv_s", "hsv_v", "optimizer",
            )}, ensure_ascii=False),
            "ultralytics": manifest["runtime"]["ultralytics"], "torch": manifest["runtime"]["torch"],
            "cuda": manifest["runtime"]["cuda"], "device": manifest["runtime"]["device"],
            "elapsed_seconds": result["elapsed_seconds"], "val_split": "val SH17 (không phải gold)",
            "val_map50": val["map50"], "val_map50_95": val["map50_95"], "val_source": str(val_path),
            "gold_map50": local.get("map50", ""), "gold_map50_95": local.get("map50_95", ""),
            "gold_source": local.get("source", ""),
            "pytorch_fps": local.get("benchmark", {}).get("pytorch", {}).get("fps", ""),
            "onnx_fps": local.get("benchmark", {}).get("onnx", {}).get("fps", ""),
            "pt_bytes": (folder / "best.pt").stat().st_size, "onnx_bytes": (folder / "best.onnx").stat().st_size,
            "pt_sha256": digest(folder / "best.pt"),
        })
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent,
                                     delete=False) as stream:
        temp = Path(stream.name)
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(old + rows)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def do_import(source: Path, run_id: str, worker: bool = False) -> int:
    manifest = verify_run(source, ROOT, run_id)
    job_dir = ROOT / "data/cloud_results" / run_id
    job_dir.mkdir(parents=True, exist_ok=True)
    if worker:
        atomic_json(job_dir / "gold_metrics.json", evaluate_gold(source, ROOT, manifest, job_dir))
        return 0
    gold: dict[str, Any] = {}
    notes = ["# RUN REPORT", "", f"Kernel {manifest['kernel']}.",
             f"Metrics: {manifest.get('metric_split', 'val SH17 (không phải gold)')}.", ""]
    if manifest["smoke"]:
        notes.append("Lần chạy smoke kiểm tra cấu hình. Không đủ điều kiện đánh giá hoặc tích hợp.")
    elif not gold_images(ROOT / "data/inbox/gold"):
        notes.append("Chưa đánh giá trên gold. Không tích hợp model.")
    else:
        try:
            env = {**os.environ, "YOLO_CONFIG_DIR": str(job_dir / "ultralytics"),
                   "YOLO_OFFLINE": "true", "YOLO_AUTOINSTALL": "false",
                   "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2",
                   "MPLCONFIGDIR": str(job_dir / "matplotlib")}
            (job_dir / "ultralytics").mkdir(exist_ok=True)
            (job_dir / "matplotlib").mkdir(exist_ok=True)
            child = subprocess.run(  # nosec B603
                [sys.executable, __file__, str(source), "--run-id", run_id, "--evaluate-worker"],
                timeout=540, check=False, capture_output=True, text=True, encoding="utf-8",
                errors="replace", env=env,
            )
            (job_dir / "gold.log").write_text(redact(child.stdout + child.stderr), encoding="utf-8")
            child.check_returncode()
            gold = json.loads((job_dir / "gold_metrics.json").read_text(encoding="utf-8"))
        except (subprocess.SubprocessError, OSError) as exc:
            notes.append(f"Đánh giá gold bị chặn: {redact(str(exc))}. Xem gold.log.")
        for exp, metrics in gold.items():
            if metrics["gate_passed"]:
                notes.append(f"{exp} đạt cổng gold. Chờ kiểm thử cảnh báo, snapshot và SQLite "
                             "trên video gán nhãn trước khi thay model đang dùng.")
            else:
                notes.append(f"{exp} không đạt cổng gold. Cần rà ảnh lỗi, nhãn và domain shift.")
    experiments_csv(job_dir.parent / "experiments.csv", source, manifest, gold)
    (job_dir / "RUN_REPORT.md").write_text("\n".join(notes) + "\n", encoding="utf-8")
    print("\n".join(notes))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--evaluate-worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if len(args.run_id) != 12 or any(value not in "0123456789abcdef" for value in args.run_id):
        parser.error("Run ID phải có 12 ký tự hex từ pipeline_state.json")
    source = args.results.resolve()
    allowed = (ROOT / "data/cloud_results" / args.run_id).resolve()
    if not allowed.is_relative_to(ROOT.resolve()) or not source.is_relative_to(allowed):
        parser.error("Đặt output của phiên trong đúng data/cloud_results/<run>")
    try:
        if source.suffix.lower() == ".zip":
            claimed_run(ROOT, args.run_id)
            # Keep verified unpacked artifacts so CSV provenance stays usable.
            with tempfile.TemporaryDirectory(dir=allowed) as stage:
                stage_path = Path(stage)
                extract_archive(source, stage_path)
                package = stage_path / "safegate-results"
                verify_run(package, ROOT, args.run_id)
                destination = allowed / "safegate-results"
                if destination.exists():
                    verify_run(destination, ROOT, args.run_id)
                else:
                    package.rename(destination)
            source = destination
        return do_import(source, args.run_id, args.evaluate_worker)
    except (KeyError, ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
