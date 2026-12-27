"""Kaggle entry point for comparable PPE detector experiments on SH17."""

from __future__ import annotations

import argparse
import io
import json
import os
import platform
import shutil
import subprocess  # nosec B404
import sys
import tempfile
import time
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from typing import Any, TextIO

from safegate.pipeline.cloud_artifacts import (
    KAGGLE_MODELS,
    atomic_json,
    digest,
    redact,
    verify_results,
    write_checksums,
)
from safegate.pipeline.sh17 import (
    find_dataset,
    prepare_four_class_ppe,
    prepare_legacy_ppe,
    prepare_sh17,
)

PLOTS = ("confusion_matrix.png", "confusion_matrix_normalized.png", "BoxPR_curve.png",
         "BoxF1_curve.png", "BoxP_curve.png", "BoxR_curve.png")


class SafeLog(io.TextIOBase):
    def __init__(self, output: TextIO, terminal: TextIO) -> None:
        self.output = output
        self.terminal = terminal
        self.pending = ""

    def write(self, text: str) -> int:
        self.pending += text.replace("\r", "\n")
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            self._publish(line + "\n")
        return len(text)

    def _publish(self, text: str) -> None:
        clean = redact(text)
        self.terminal.write(clean)
        self.output.write(clean)

    def flush(self) -> None:
        self.terminal.flush()
        self.output.flush()

    def finish(self) -> None:
        if self.pending:
            self._publish(self.pending + "\n")
            self.pending = ""
        self.flush()


def eval_metrics(result: Any, names: list[str]) -> dict[str, Any]:
    box = result.box
    per_class = {}
    for index, class_id in enumerate(box.ap_class_index):
        precision = float(box.p[index])
        recall = float(box.r[index])
        per_class[names[int(class_id)]] = {
            "precision": precision, "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "map50": float(box.ap50[index]), "map50_95": float(box.ap[index]),
        }
    return {"precision": float(box.mp), "recall": float(box.mr),
            "f1": float(sum(box.f1) / len(box.f1)) if len(box.f1) else 0.0,
            "map50": float(box.map50), "map50_95": float(box.map), "per_class": per_class}


def names_match(model: Any, names: list[str]) -> bool:
    actual = model.names
    return (list(actual) == names if isinstance(actual, list)
            else actual == dict(enumerate(names)))


def check_onnx(path: Path, image_size: int) -> None:
    import numpy as np
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])
    tensor = session.get_inputs()[0]
    shape = [size if isinstance(size, int) else fallback
             for size, fallback in zip(tensor.shape, (1, 3, image_size, image_size), strict=True)]
    output = session.run(None, {tensor.name: np.zeros(shape, dtype=np.float32)})
    if not output or not np.isfinite(output[0]).all():
        raise RuntimeError("ONNX không suy luận thành công")


def copy_file(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def seed_trainer() -> Any:
    from ultralytics.models.yolo.detect import DetectionTrainer
    from ultralytics.nn.tasks import DetectionModel

    class PreserveCheckpointTrainer(DetectionTrainer):
        def get_model(self, cfg: Any = None, weights: Any = None, verbose: bool = True) -> Any:
            if not isinstance(weights, DetectionModel):
                raise TypeError("Cần mô hình detection đã nạp từ checkpoint")
            # Rebuilding from YAML can recreate the classification head with a different width.
            model = deepcopy(weights).float()
            model.yaml["end2end"] = bool(model.end2end)
            print(f"Preserved seed head: {len(model.state_dict())} tensors, end2end={model.end2end}")
            return model

    return PreserveCheckpointTrainer


def train_experiment(exp: str, plan: dict[str, Any], work: Path, output: Path,
                     data: Path, names: list[str], budget: float,
                     parent: Path | None = None, initial: Path | None = None,
                     seed_weights: Path | None = None) -> dict[str, Any]:
    out = output / exp
    out.mkdir()
    run = work / "runs" / exp
    smoke = plan["smoke"]
    epochs = 1 if smoke else plan["epochs"]
    device = "cpu" if plan["synthetic"] else "0"
    batch = 1 if plan["synthetic"] else plan["batch"]
    imgsz = 320 if plan["synthetic"] else plan["imgsz"]
    workers = 0 if plan["synthetic"] else min(plan["workers"], os.cpu_count() or 1)
    prev = parent / exp if parent else None
    if prev is not None and (prev / ".done").is_file():
        for artifact in prev.iterdir():
            copy_file(artifact, out / artifact.name)
        return json.loads((out / "summary.json").read_text(encoding="utf-8"))
    from ultralytics import YOLO

    resume = prev is not None and (prev / "last.pt").is_file()
    source = KAGGLE_MODELS[exp] + (".yaml" if plan["synthetic"] else ".pt")
    if initial is not None:
        source = str(initial / exp / "best.pt")
    if seed_weights is not None:
        source = str(seed_weights)
    if resume and prev is not None:
        source = str(prev / "last.pt")
        for file in ("best.pt", "results.csv"):
            dest = run / "weights" / file if file.endswith(".pt") else run / file
            copy_file(prev / file, dest)
    started = time.monotonic()
    deadline = started + budget
    reason = {"completed": False, "ended_for_budget": False, "epoch": 0}

    def budget_check(trainer: Any) -> None:
        elapsed = time.monotonic() - started
        completed_in_session = trainer.epoch - trainer.start_epoch + 1
        if not smoke and time.monotonic() + elapsed / completed_in_session >= deadline:
            reason["ended_for_budget"] = True
            trainer.stop = True

    def keep_checkpoint(trainer: Any) -> None:
        # final_eval() strips the optimizer from Ultralytics' own last.pt.
        copy_file(Path(trainer.last), out / "last.pt")
        epoch = trainer.epoch + 1
        stopped_early = epoch - trainer.stopper.best_epoch >= trainer.stopper.patience
        reason["completed"] = epoch >= epochs or stopped_early
        reason["epoch"] = epoch

    model = YOLO(source)
    if seed_weights is not None and not names_match(model, names):
        raise ValueError("Lớp của checkpoint khởi tạo không khớp tập dữ liệu")
    model.add_callback("on_train_epoch_end", budget_check)
    model.add_callback("on_model_save", keep_checkpoint)
    common = {"device": device, "imgsz": imgsz, "batch": batch, "workers": workers,
                  "patience": plan["patience"], "save_period": 5, "cache": False,
                  "val": True, "plots": True}
    print(f"{exp}: seed={plan['seed']}, batch={batch}, workers={workers}, "
          f"device={device}, epochs={epochs}, ngân sách={budget:.0f}s, resume={resume}")
    if resume:
        model.train(resume=True, **common)
    else:
        tuning = {"optimizer": "AdamW", "lr0": .0005, "warmup_epochs": 1.0} if initial else {}
        if seed_weights is not None:
            tuning = {"optimizer": "AdamW", "lr0": .0002, "warmup_epochs": 1.0,
                      "close_mosaic": 3, "scale": .25, "trainer": seed_trainer(),
                      "end2end": bool(model.model.end2end)}
        if plan.get("four_class"):
            tuning.update(lr0=.0001, scale=.15, close_mosaic=2)
        model.train(data=str(data), epochs=epochs, seed=plan["seed"], deterministic=True,
                    amp=device != "cpu", mosaic=.35 if seed_weights else 1.0, fliplr=.5,
                    hsv_h=.01, hsv_s=.35, hsv_v=.25,
                    project=str(run.parent), name=run.name, exist_ok=True, **common, **tuning)
    trainer = model.trainer
    if trainer is None:
        raise RuntimeError("Ultralytics chưa tạo đối tượng trainer")
    actual_batch = int(trainer.batch_size)
    if actual_batch != batch:
        raise RuntimeError(f"Batch thực tế {actual_batch} khác batch đã cấu hình {batch}")
    actual_run = Path(trainer.save_dir)
    for file in ("results.csv", "args.yaml"):
        copy_file(actual_run / file, out / file)
    copy_file(Path(trainer.best), out / "best.pt")
    best = YOLO(str(out / "best.pt"))
    if not names_match(best, names):
        raise ValueError("Lớp trong best.pt không khớp schema đã train")
    evaluation = best.val(data=str(data), split="val", imgsz=imgsz, device=device,
                          batch=batch, workers=workers, plots=True,
                          project=str(work / "eval"), name=exp, exist_ok=True)
    atomic_json(out / "metrics.json", eval_metrics(evaluation, names))
    for name in PLOTS:
        plot = Path(evaluation.save_dir) / name
        if plot.is_file():
            copy_file(plot, out / name)
    onnx = Path(best.export(format="onnx", imgsz=imgsz, dynamic=exp == "E3", simplify=False,
                            device="cpu", opset=17))
    check_onnx(onnx, imgsz)
    if exp == "E3":
        check_onnx(onnx, 416)
    summary = {**reason, "seed": plan["seed"], "batch": actual_batch, "imgsz": imgsz,
               "workers": workers, "elapsed_seconds": time.monotonic() - started,
               "model": KAGGLE_MODELS[exp], "resumed": resume}
    atomic_json(out / "summary.json", summary)
    if reason["completed"]:
        (out / ".done").write_text("completed\n", encoding="utf-8")
    return summary


def checked_seed(mount: Path, plan: dict[str, Any]) -> Path | None:
    if (record := plan.get("seed_weights")) is None:
        return None
    slug = record["dataset"].split("/")[-1]
    matches = [path for path in mount.rglob("best.pt") if slug in path.parts]
    if (len(matches) != 1 or matches[0].stat().st_size != record["bytes"]
            or digest(matches[0]) != record["sha256"]):
        raise ValueError("Trọng số Kaggle không khớp hồ sơ SHA-256 của checkpoint người dùng")
    return matches[0]


def resume_source(mount: Path, plan: dict[str, Any], *, initial: bool = False) -> Path | None:
    parent = plan.get("initial_run" if initial else "parent")
    if not parent:
        return None
    matches = []
    for path in mount.rglob("safegate-results/manifest_results.json"):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if manifest.get("run_id") == parent:
            verified = verify_results(path.parent)
            if (verified["kernel"] != plan["initial_kernel" if initial else "parent_kernel"]
                    or verified["training_hash"] != plan["initial_hash" if initial else "training_hash"]
                    or verified["synthetic"] or verified["smoke"]):
                raise ValueError("Checkpoint cha không thuộc chuỗi huấn luyện này")
            if initial and (verified.get("legacy_ppe") != plan["legacy_ppe"]
                            or not verified["results"]["E3"]["completed"]):
                raise ValueError("Checkpoint fine-tune chưa được xác minh")
            matches.append(path.parent)
    if len(matches) != 1:
        raise ValueError("Cần đúng một output kernel cha đã xác minh")
    return matches[0]


def initialize(plan: dict[str, Any], bundle: Path, work: Path) -> dict[str, Any]:
    (work / "ultralytics").mkdir()
    (work / "matplotlib").mkdir()
    os.environ["YOLO_CONFIG_DIR"] = str(work / "ultralytics")
    os.environ["MPLCONFIGDIR"] = str(work / "matplotlib")
    os.environ["YOLO_OFFLINE"] = "true" if plan["synthetic"] else "false"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    if not plan["synthetic"]:
        nvidia_smi = shutil.which("nvidia-smi")
        if nvidia_smi is None:
            raise RuntimeError("Không tìm thấy nvidia-smi trong phiên Kaggle")
        gpu = subprocess.run(  # nosec B603
            [nvidia_smi], capture_output=True, text=True, timeout=20, check=False,
        )
        print(gpu.stdout)
        if gpu.returncode:
            raise RuntimeError("Kaggle chưa cấp GPU, kiểm tra accelerator và quota")
        installer = subprocess.run(  # nosec B603
            [sys.executable, "-m", "pip", "--disable-pip-version-check", "--timeout", "15",
             "--retries", "1", "install", "--index-url", "https://pypi.org/simple",
             "-r", str(bundle / "requirements.txt")],
            capture_output=True, text=True, timeout=600, check=False,
        )
        print(installer.stdout)
        print(installer.stderr)
        installer.check_returncode()
    import torch
    import ultralytics

    if plan["synthetic"]:
        torch.set_num_threads(2)
    requested = (bundle / "requirements.txt").read_text(encoding="utf-8").splitlines()[0]
    if ultralytics.__version__ != requested.partition("==")[2]:
        raise RuntimeError("Phiên bản Ultralytics không khớp yêu cầu")
    if not plan["synthetic"] and not torch.cuda.is_available():
        raise RuntimeError("Torch không nhận CUDA dù đã yêu cầu GPU")
    runtime = {"python": platform.python_version(), "torch": str(torch.__version__),
               "cuda": torch.version.cuda, "ultralytics": ultralytics.__version__,
               "device": "cpu" if plan["synthetic"] else torch.cuda.get_device_name(0)}
    print(f"Runtime {runtime}, commit={plan['commit']}, seed={plan['seed']}")
    return runtime


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--mount", type=Path, default=Path("/kaggle/input"))
    parser.add_argument("--work", type=Path, default=Path(tempfile.gettempdir()) / "safegate-sh17")
    parser.add_argument("--output", type=Path, default=Path("/kaggle/working/safegate-results"))
    args = parser.parse_args(argv)
    args.bundle = args.bundle.resolve()
    args.mount = args.mount.resolve()
    args.work = args.work.resolve()
    args.output = args.output.resolve()
    plan = json.loads((args.bundle / "plan.json").read_text(encoding="utf-8"))
    if plan["synthetic"] and any("SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO" not in str(path)
                                 for path in (args.work, args.output)):
        parser.error("Đầu ra local smoke phải ở thư mục SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO")
    args.work.mkdir(parents=True)
    args.output.mkdir(parents=True)
    started = time.monotonic()
    summary = {}
    with (args.output / "training.log").open("x", encoding="utf-8") as stream:
        log = SafeLog(stream, sys.stdout)
        with redirect_stdout(log), redirect_stderr(log):
            try:
                runtime = initialize(plan, args.bundle, args.work)
                if plan.get("four_class"):
                    slug = plan["legacy_ppe"].split("/")[-1]
                    candidates = [p.parent for p in args.mount.rglob("data.yaml")
                                  if slug in p.parts and (p.parent / "images/val").is_dir()]
                    if len(candidates) != 1:
                        raise ValueError("Không tìm thấy đúng một bộ ảnh PPE bốn lớp")
                    data, names = prepare_four_class_ppe(
                        candidates[0], args.work / "dataset", args.output,
                        seed=plan["seed"], limit=plan["sample_limit"],
                    )
                elif plan.get("legacy_ppe"):
                    slug = plan["legacy_ppe"].split("/")[-1]
                    candidates = [p.parent for p in args.mount.rglob("data.yaml")
                                  if slug in p.parts and (p.parent / "valid/images").is_dir()]
                    if len(candidates) != 1:
                        raise ValueError("Không tìm thấy đúng một bộ train/valid cho PPE cũ")
                    data, names = prepare_legacy_ppe(
                        candidates[0], args.work / "dataset", args.output, seed=plan["seed"],
                        limit=200 if plan["smoke"] else plan["sample_limit"],
                        keep_ids=bool(plan.get("seed_weights")), repeat_vests=plan.get("repeat_vests", 0),
                    )
                else:
                    root = find_dataset(args.mount, plan["dataset"].split("/")[1])
                    data, names = prepare_sh17(
                        root, args.work / "dataset", args.output, args.bundle / "class_map.yaml",
                        seed=plan["seed"], hands=plan["hands"], limit=200 if plan["smoke"] else plan.get("sample_limit"),
                        synthetic=plan["synthetic"], focus_ppe=plan.get("focus_ppe", False),
                    )
                parent = resume_source(args.mount, plan)
                initial = resume_source(args.mount, plan, initial=True) if parent is None else None
                seed_weights = checked_seed(args.mount, plan) if parent is None else None
                for index, exp in enumerate(plan["experiments"]):
                    remaining = plan["session_seconds"] - plan["finalize_seconds"] - (time.monotonic() - started)
                    if remaining <= 0:
                        raise RuntimeError("Hết ngân sách phiên trước khi bắt đầu thí nghiệm")
                    summary[exp] = train_experiment(
                        exp, plan, args.work, args.output, data, names,
                        remaining / (len(plan["experiments"]) - index), parent, initial, seed_weights,
                    )
            finally:
                log.finish()
    manifest = {**plan, "schema": 1, "classes": names, "runtime": runtime,
                "results": summary, "elapsed_seconds": time.monotonic() - started,
                "metric_split": "val SH17 (không phải gold)"}
    if plan["synthetic"]:
        manifest["metric_split"] = "synthetic validation"
        manifest["warning"] = "SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO"
    elif plan.get("sample_limit"):
        manifest["metric_split"] = "val SH17 (tập con theo seed, không phải gold)"
    if plan.get("legacy_ppe"):
        manifest["metric_split"] = f"validation của {plan['legacy_ppe'].split('/')[-1]} (không phải gold)"
    atomic_json(args.output / "manifest_results.json", manifest)
    write_checksums(args.output)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(redact(f"LỖI SAFEGATE: {exc}"), file=sys.stderr)
        raise SystemExit(1) from None
