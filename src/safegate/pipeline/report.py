from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .common import SYNTHETIC_WARNING


def write_run_report(output: Path, stages: dict[str, object], synthetic: bool = False) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    title = SYNTHETIC_WARNING + "\n" if synthetic else ""
    lines = [f"# RUN REPORT {datetime.now().isoformat()}", title, "", "```json", str(stages), "```", ""]
    output.write_text("\n".join(lines), encoding="utf-8")
    return output
