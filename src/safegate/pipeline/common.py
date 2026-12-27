from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

SYNTHETIC_MARKER = "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO"
SYNTHETIC_WARNING = "SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO"


def gold_hashes(rows: list[dict[str, str]]) -> set[str]:
    return {row["sha256"] for row in rows if row["split"] == "gold" and row.get("sha256")}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def safe_extract_zip(zip_path: Path, destination: Path, max_bytes: int = 2_000_000_000) -> None:
    import zipfile
    destination.mkdir(parents=True, exist_ok=True)
    total = 0
    root = destination.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = Path(info.filename)
            if name.is_absolute() or ".." in name.parts:
                raise ValueError(f"Unsafe zip path: {info.filename}")
            total += info.file_size
            if total > max_bytes:
                raise ValueError("Zip extraction limit exceeded")
            target = (destination / name).resolve()
            if root not in target.parents and target != root:
                raise ValueError(f"Unsafe zip target: {info.filename}")
        archive.extractall(destination)
