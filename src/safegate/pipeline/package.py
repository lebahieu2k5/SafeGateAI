from __future__ import annotations

import json
import shutil
from pathlib import Path

from .common import SYNTHETIC_WARNING


def create_kaggle_package(root: Path, dataset: Path, output: Path, *, synthetic: bool = False) -> Path:
    """Create a small reproducible package; source data is copied only by caller choice."""
    output.mkdir(parents=True, exist_ok=True)
    banner = SYNTHETIC_WARNING + "\n\n" if synthetic else ""
    (output / "README.md").write_text(
        f"# SafeGate Kaggle package\n\n{banner}"
        "Run `notebooks/kaggle_train_sh17.ipynb` on Kaggle GPU.\n"
        "This package contains normalized metadata only; attach the authorized dataset in Kaggle.\n",
        encoding="utf-8",
    )
    notebook = root / "notebooks" / "kaggle_train_sh17.ipynb"
    if notebook.exists():
        shutil.copy2(notebook, output / notebook.name)
    (output / "package_manifest.json").write_text(json.dumps({
        "dataset": str(dataset),
        "warning": SYNTHETIC_WARNING if synthetic else "Do not package data without verified license.",
    }, indent=2), encoding="utf-8")
    return output
