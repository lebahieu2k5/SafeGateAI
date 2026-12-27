"""SafeGate one-command inbox pipeline (safe A-D/package smoke implementation)."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import yaml

from safegate.pipeline.cloud_artifacts import update_state
from safegate.pipeline.common import SYNTHETIC_MARKER, SYNTHETIC_WARNING
from safegate.pipeline.package import create_kaggle_package
from safegate.pipeline.report import write_run_report
from safegate.pipeline.scan import scan_inbox
from safegate.pipeline.split import split_dataset
from safegate.pipeline.validate import validate_manifest

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("local", "kaggle-package", "auto"), default="auto")
    parser.add_argument("--stage", default=None)
    parser.add_argument("--resume-from", default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--clean-derived", action="store_true")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/pipeline.yaml")
    parser.add_argument("--inbox", type=Path, default=ROOT / "data/inbox")
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8")) if args.config.exists() else {}
    class_map_path = ROOT / "configs/class_map.yaml"
    if class_map_path.exists():
        class_map = yaml.safe_load(class_map_path.read_text(encoding="utf-8"))
        target = class_map.get("target", {}).get("names", {})
        enabled = set(class_map.get("target", {}).get("enabled", []))
        config.setdefault("validation", {})["allowed_class_ids"] = [
            int(key) for key, value in target.items() if value in enabled
        ]
    inbox = args.inbox
    synthetic = "SYNTHETIC" in str(inbox).upper()
    synthetic_root = next((parent for parent in inbox.parents
                           if SYNTHETIC_MARKER in parent.name.upper()),
                          ROOT / "data" / SYNTHETIC_MARKER)
    derived = synthetic_root / "derived" if synthetic else ROOT / "data"
    report_root = synthetic_root / "reports" if synthetic else ROOT / "docs/results"
    package_root = synthetic_root / "kaggle_package" if synthetic else ROOT / "dist/kaggle_package"
    if args.dry_run:
        print(f"DRY RUN: would scan {inbox}; inbox is never modified")
        return 0
    manifest = derived / "manifest.csv"
    state_path = derived / "pipeline_state.json"
    cleanable = (derived / "ppe", derived / "splits", package_root)
    outputs = (*cleanable, manifest, state_path, report_root, derived / "_pipeline_extract")
    project = ROOT.resolve()
    protected = (inbox.resolve(), (project / "data/inbox").resolve())
    for path in outputs:
        resolved = path.resolve()
        if (project not in resolved.parents
                or any(resolved.is_relative_to(source) or source.is_relative_to(resolved)
                       for source in protected)):
            parser.error(f"Output overlaps an inbox or leaves the project: {path}")
    if args.clean_derived:
        for path in cleanable:
            if path.exists():
                shutil.rmtree(path)
    state: dict[str, object] = {}
    if synthetic:
        state["warning"] = SYNTHETIC_WARNING
    state["A_scan"] = scan_inbox(inbox, manifest)
    state["B_validate"] = validate_manifest(
        manifest, config, report_root / "pipeline_validation.txt", synthetic=synthetic,
    )
    validation = state["B_validate"]
    if isinstance(validation, dict) and not validation["passed"] and not args.force:
        print("PIPELINE STOPPED: quality gates failed; add data or use --force for a smoke run")
        write_run_report(report_root / "RUN_REPORT_latest.md", state, synthetic=synthetic)
        return 2
    state["D_split"] = split_dataset(manifest, derived / "ppe")
    if args.mode in ("auto", "kaggle-package"):
        state["E_package"] = str(create_kaggle_package(ROOT, derived / "ppe", package_root, synthetic=synthetic))
        state["F_evaluate"] = {"status": "external", "reason": "Use scripts/kaggle_train.py and scripts/import_results.py"}
        state["G_integrate"] = {"status": "blocked", "reason": "Evaluation has not passed"}
    state["H_report"] = "generated"
    update_state(state_path, state, retain={"kaggle"})
    report = write_run_report(report_root / "RUN_REPORT_latest.md", state, synthetic=synthetic)
    print(f"Pipeline completed through dataset preparation: {report}")
    if args.mode in ("auto", "kaggle-package"):
        print("Kaggle package created; training/evaluation/integration remain blocked until results are supplied.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
