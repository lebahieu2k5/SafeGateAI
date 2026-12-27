"""Verify a bounded set of mutants in a disposable synthetic workspace."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

MUTATIONS = [
    ("core/gate.py", "movement == self.allowed_direction", "movement != self.allowed_direction", "tests/test_core.py"),
    ("core/voting.py", "observed >= self.min_observations", "observed > self.min_observations", "tests/test_core.py"),
    ("core/rules.py", "len(missing) >= 2", "len(missing) > 2", "tests/test_core.py"),
    ("pipeline/split.py", "i < cut", "i <= cut", "tests/test_review_properties.py"),
    ("pipeline/validate.py", "missing == 0", "missing >= 0",
     "tests/test_pipeline.py::test_quality_gate_rejects_missing_label"),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path("src"))
    parser.add_argument("--label", default="after")
    args = parser.parse_args()
    root = Path("dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_opt_mutation")
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as name:
        workspace = Path(name).resolve()
        source = workspace / "src"
        shutil.copytree(args.source, source, ignore=shutil.ignore_patterns("__pycache__"))
        (workspace / "pytest.ini").touch()
        env = {**os.environ, "PYTHONPATH": str(source), "PYTHONDONTWRITEBYTECODE": "1"}
        for module, original, changed, testfile in MUTATIONS:
            target = source / "safegate" / module
            initial = target.read_text(encoding="utf-8")
            if original not in initial and module == "core/voting.py":
                original, changed = "len(observed) < self.min_observations", "len(observed) <= self.min_observations"
            if initial.count(original) != 1:
                raise ValueError(f"Unrecognized mutation site in {module}")
            command = [sys.executable, "-m", "pytest", "-c", str(workspace / "pytest.ini"),
                       "--timeout=30", "--randomly-seed=17", "-q", testfile, "--basetemp", str(workspace / "pytest")]
            control = subprocess.run(command, env=env, capture_output=True, text=True,
                                     timeout=60, check=False)  # nosec B603
            if control.returncode:
                raise RuntimeError(f"Control failed: {module}\n{control.stdout}")
            target.write_text(initial.replace(original, changed, 1), encoding="utf-8")
            try:
                run = subprocess.run(command, env=env, capture_output=True, text=True,
                                     timeout=60, check=False)  # nosec B603
            finally:
                target.write_text(initial, encoding="utf-8")
            if run.returncode not in (0, 1):
                raise RuntimeError(f"Mutation run failed: {module}\n{run.stdout}")
            (root / f"{args.label}-{target.stem}.log").write_text(
                "SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO\n" + run.stdout + run.stderr, encoding="utf-8",
            )
            print(module, "killed" if run.returncode == 1 else "survived", flush=True)


if __name__ == "__main__":
    main()
