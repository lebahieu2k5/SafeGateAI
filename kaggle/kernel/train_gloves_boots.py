"""Bounded private Kaggle fine-tune; preserves the two-class seed's exact head."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from time import monotonic
from typing import Any

CLASSES = {0: "boots", 1: "gloves"}
SEED = "867edd775cc3b0dac7b77c65b50a9acd372c512ba558be137b634f8d1fe5253a"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def metrics(result: Any) -> dict[str, Any]:
    box = result.box
    return {"map50": float(box.map50), "map50_95": float(box.map),
            "precision": float(box.mp), "recall": float(box.mr),
            "per_class": {CLASSES[int(c)]: {"ap50": float(box.ap50[i]),
                                           "recall": float(box.r[i]), "precision": float(box.p[i])}
                          for i, c in enumerate(box.ap_class_index)}}


def worker() -> None:
    import torch
    import yaml
    from ultralytics import YOLO, __version__
    from ultralytics.models.yolo.detect import DetectionTrainer

    if __version__ != "8.4.242" or not torch.cuda.is_available():
        raise RuntimeError("Requires Ultralytics 8.4.242 and Kaggle GPU")
    candidates = list(Path("/kaggle/input").rglob("source_manifest.json"))
    candidates = [p for p in candidates if (p.parent / "seed.pt").is_file()]
    if len(candidates) != 1:
        raise RuntimeError("Attach exactly one prepared gloves/boots dataset")
    source = candidates[0].parent
    if digest(source / "seed.pt") != SEED:
        raise ValueError("Seed checksum mismatch")
    for line in (source / "checksums.sha256").read_text().splitlines():
        sha, name = line.split("  ", 1)
        path = (source / name).resolve()
        if not path.is_relative_to(source.resolve()) or not path.is_file() or digest(path) != sha:
            raise ValueError(f"Dataset checksum mismatch: {name}")
    output = Path("/kaggle/working/gloves_boots_results")
    output.mkdir(exist_ok=False)
    data = output / "data.yaml"
    data.write_text(yaml.safe_dump({"path": str(source / "dataset"), "train": "train/images",
                                    "val": "val/images", "names": CLASSES}), encoding="utf-8")
    seed = YOLO(str(source / "seed.pt"))
    if seed.names != CLASSES or seed.task != "detect":
        raise ValueError("Seed classes/task mismatch")
    original_state = {key: value.clone() for key, value in seed.model.state_dict().items()}

    class PreserveHeadTrainer(DetectionTrainer):
        def get_model(self, cfg: Any = None, weights: Any = None, verbose: bool = True) -> Any:
            model = deepcopy(weights).float()
            model.yaml["end2end"] = bool(model.end2end)
            if set(model.state_dict()) != set(original_state) or any(
                not torch.equal(v, original_state[k].float()) for k, v in model.state_dict().items()
            ):
                raise RuntimeError("Seed tensor preservation failed")
            print(f"Preserved all {len(original_state)} seed tensors; end2end={model.end2end}")
            return model

    options = {"data": str(data), "imgsz": 512, "device": 0, "batch": 8, "workers": 2,
               "plots": False, "verbose": False, "project": str(output), "exist_ok": False}
    baseline = metrics(seed.val(**options, name="baseline"))
    # Validation may fuse layers in-place; reload the untouched training seed.
    seed = YOLO(str(source / "seed.pt"))
    deadline = monotonic() + 1100

    def budget(trainer: Any) -> None:
        elapsed = monotonic() - started
        epochs = trainer.epoch - trainer.start_epoch + 1
        if monotonic() + elapsed / max(epochs, 1) >= deadline:
            trainer.stop = True

    def retain_resume(trainer: Any) -> None:
        import shutil
        shutil.copy2(trainer.last, output / "resume_with_optimizer.pt")

    started = monotonic()
    seed.add_callback("on_train_epoch_end", budget)
    seed.add_callback("on_model_save", retain_resume)
    seed.train(**options, name="candidate", epochs=20, patience=6, trainer=PreserveHeadTrainer,
               optimizer="AdamW", lr0=.0001, lrf=.1, cos_lr=True, warmup_epochs=1,
               freeze=10, mosaic=.25, close_mosaic=5, mixup=0., copy_paste=0.,
               degrees=5., translate=.05, scale=.2, fliplr=.5, flipud=0.,
               hsv_h=.01, hsv_s=.25, hsv_v=.2, seed=42, deterministic=True,
               amp=True, cache=False, save=True, save_period=5,
               end2end=bool(seed.model.end2end))
    best = Path(seed.trainer.best)
    candidate = YOLO(str(best))
    measured = metrics(candidate.val(**options, name="candidate_validation"))
    report = {"classes": CLASSES, "seed_sha256": SEED, "candidate_sha256": digest(best),
              "runtime": __version__, "split": "validation, not independent gold",
              "baseline": baseline, "candidate": measured,
              "candidate_better_map50_95": measured["map50_95"] > baseline["map50_95"],
              "automatic_promotion": False, "elapsed_training_seconds": monotonic() - started,
              "limitations": ["No independent test/gold", "No person-level missing PPE model",
                              "Freeze10 and LR are conservative starting choices, not proven optimal"]}
    (output / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    files = sorted(p for p in output.rglob("*") if p.is_file())
    (output / "checksums.sha256").write_text("".join(
        f"{digest(p)}  {p.relative_to(output).as_posix()}\n" for p in files), encoding="utf-8")
    print(json.dumps(report, indent=2))


def main() -> None:
    if "--worker" in sys.argv:
        worker()
        return
    env = {**os.environ, "YOLO_AUTOINSTALL": "false", "YOLO_CONFIG_DIR": "/kaggle/working/.yolo"}
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--disable-pip-version-check",
                    "ultralytics==8.4.242"], check=True, timeout=120, env=env)  # nosec B603
    subprocess.run([sys.executable, __file__, "--worker"], check=True,
                   timeout=1620, env=env)  # nosec B603


if __name__ == "__main__":
    main()