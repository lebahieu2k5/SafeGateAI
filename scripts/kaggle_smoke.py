"""Run the real kernel end-to-end on a small, isolated synthetic SH17 fixture."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess  # nosec B404
import sys
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import yaml

from safegate.pipeline.cloud_artifacts import atomic_json, verify_results

ROOT = Path(__file__).resolve().parents[1]
DATASET = "mugheesahmad/sh17-dataset-for-ppe-detection"
MARKER = "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO"


def make_fixture(mount: Path) -> None:
    dataset = mount / DATASET.split("/")[1]
    images = dataset / "images"
    labels = dataset / "labels"
    images.mkdir(parents=True)
    labels.mkdir()
    rows = []
    for index in range(36):
        stem = f"shape_{index:03d}"
        rows.append(f"{stem}.jpg")
        frame = np.zeros((192, 256, 3), dtype=np.uint8)
        cv2.rectangle(frame, (80, 30), (150, 175), (20, 180, 235), 2)
        cv2.rectangle(frame, (92, 25), (135, 52), (30, 150, 230), -1)
        cv2.putText(frame, str(index), (4, 25), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 1)
        if not cv2.imwrite(str(images / rows[-1]), frame):
            raise OSError("Không ghi được ảnh synthetic")
        (labels / f"{stem}.txt").write_text(
            "0 .45 .54 .32 .78\n12 .45 .22 .15 .18\n10 .45 .18 .18 .15\n"
            "9 .56 .48 .07 .09\n16 .45 .48 .23 .29\n14 .44 .8 .1 .1\n", encoding="utf-8",
        )
    for split, names in (("train", rows[:24]), ("val", rows[24:])):
        (dataset / f"{split}_files.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
    config = yaml.safe_load((ROOT / "configs/class_map.yaml").read_text(encoding="utf-8"))
    (dataset / "sh17.yaml").write_text(
        yaml.safe_dump({"names": config["source"]["names"]}), encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    run_id = uuid4().hex[:12]
    root = (args.output or ROOT / "dist" / f"{MARKER}_kaggle_{run_id}").resolve()
    if (not root.is_relative_to((ROOT / "dist").resolve())
            or not any(MARKER in part for part in root.parts)):
        parser.error("Cần đích mới có marker synthetic nằm trong dist")
    root.mkdir(parents=True)
    bundle = root / "bundle"
    bundle.mkdir()
    for path in ("configs/class_map.yaml", "kaggle/kernel/requirements.txt"):
        shutil.copy2(ROOT / path, bundle)
    atomic_json(bundle / "plan.json", {
        "synthetic": True, "smoke": True, "dataset": DATASET,
        "seed": 42, "hands": False, "session_seconds": 300, "finalize_seconds": 60,
        "experiments": ["E1"], "commit": "local-synthetic", "kernel": "synthetic/local-smoke",
        "training_hash": "local", "run_id": run_id, "epochs": 1,
        "patience": 3, "workers": 0, "batch": 1, "imgsz": 320,
    })
    make_fixture(root / "input")
    env = {**os.environ, "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2",
           "PYTHONPATH": os.pathsep.join((str(ROOT), str(ROOT / "src")))}
    result = subprocess.run(  # nosec B603
        [sys.executable, "-u", str(ROOT / "kaggle/kernel/train_sh17.py"),
         "--bundle", str(bundle), "--mount", str(root / "input"),
         "--work", str(root / "work"), "--output", str(root / "output")],
        cwd=ROOT, env=env, timeout=300, check=False,
    )
    if result.returncode:
        return result.returncode
    verify_results(root / "output")
    print(f"SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO. Artifact và SHA-256: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
