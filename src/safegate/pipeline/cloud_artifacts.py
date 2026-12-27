"""Integrity and logging helpers shared by the Kaggle kernel and importer."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any
from zipfile import ZipFile

MAX_BYTES = 2_000_000_000
KAGGLE_MODELS = {"E1": "yolo11n", "E2": "yolo11s", "E3": "yolo26n"}
LEGACY_PPE_DATASET = "example-owner/test-t2"
LEGACY_PPE_NAMES = ("hardhat", "safety-vest")
ORIGINAL_PPE_NAMES = (*map(str, range(8)), "helmet", "safety_vest")
ORIGINAL_PPE_DATASET = "example-owner/test-3"
FOUR_CLASS_PPE_DATASET = "example-owner/test-4"
FOUR_CLASS_PPE_NAMES = ("helmet", "no_helmet", "vest", "no_vest")
_SECRET = re.compile(
    r"(?i)\b(KAGGLE_API_TOKEN|KAGGLE_KEY|access_token|token|api[_-]?key|"
    r"authorization|password|signature|x-goog-signature)\b"
    r"[\"']?\s*[:=]\s*[\"']?(?:bearer\s+)?[^\s&\"',;]+"
    r"|\b(?:KGAT_|ghp_|github_pat_|AKIA|sk-(?:proj-)?)[A-Za-z0-9_-]{12,}"
    r"|\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"
    r"|https?://[^\s'\"?#]+\?[^\s'\"]+"
)


def redact(message: str) -> str:
    return _SECRET.sub("[REDACTED]", message)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        temp = Path(stream.name)
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def update_state(path: Path, fields: dict[str, Any], *,
                 retain: set[str] | None = None) -> None:
    from filelock import FileLock

    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path.with_suffix(".lock")), timeout=2):
        prior = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if retain is not None:
            prior = {name: value for name, value in prior.items() if name in retain}
        atomic_json(path, {**prior, **fields})


def safe_member(root: Path, name: str) -> Path:
    parts = PurePosixPath(name).parts
    if (not parts or any(part != ".done" and (not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part)
                         or part.endswith(".")
                         or part.split(".")[0].upper() in {
                             "CON", "AUX", "PRN", "NUL",
                             *(f"COM{i}" for i in range(1, 10)),
                             *(f"LPT{i}" for i in range(1, 10)),
                         }) for part in parts)
            or "\\" in name):
        raise ValueError("Tên tệp kết quả không hợp lệ")
    target = root.joinpath(*parts)
    if target.resolve() != target.absolute() or not target.is_relative_to(root):
        raise ValueError("Tệp kết quả có liên kết hoặc nằm ngoài thư mục")
    return target


def extract_archive(source: Path, root: Path, max_bytes: int = MAX_BYTES) -> None:
    """Extract bounded regular files to an already allocated empty directory."""
    with ZipFile(source) as archive:
        entries = archive.infolist()
        if len(entries) > 2000 or sum(item.file_size for item in entries) > max_bytes:
            raise ValueError("ZIP vượt giới hạn dữ liệu")
        targets: set[str] = set()
        for item in entries:
            target = safe_member(root, item.filename)
            key = str(target).casefold()
            if key in targets or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError("ZIP có đường dẫn trùng hoặc liên kết")
            targets.add(key)
        remaining = max_bytes
        for item in entries:
            target = safe_member(root, item.filename)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as reader, target.open("xb") as writer:
                while chunk := reader.read(1024 * 1024):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise ValueError("ZIP vượt giới hạn giải nén")
                    writer.write(chunk)


def write_checksums(root: Path) -> None:
    files = sorted(path for path in root.rglob("*") if path.is_file()
                   and path.name != "checksums.sha256")
    with (root / "checksums.sha256").open("w", encoding="utf-8") as stream:
        for path in files:
            stream.write(f"{digest(path)}  {path.relative_to(root).as_posix()}\n")


def verify_results(root: Path) -> dict[str, Any]:
    root = root.resolve()
    verified: set[str] = set()
    checksum_file = safe_member(root, "checksums.sha256")
    if checksum_file.stat().st_size > 256_000:
        raise ValueError("Danh sách SHA-256 vượt giới hạn")
    total = 0
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        checksum, delimiter, name = line.partition("  ")
        if not delimiter or not re.fullmatch(r"[a-f0-9]{64}", checksum):
            raise ValueError("Dòng SHA-256 không hợp lệ")
        target = safe_member(root, name)
        normalized = target.relative_to(root).as_posix()
        if name != normalized or name.casefold() in verified or name == "checksums.sha256":
            raise ValueError("Tệp SHA-256 bị lặp hoặc không chuẩn")
        total += target.stat().st_size
        if total > MAX_BYTES or digest(target) != checksum:
            raise ValueError(f"SHA-256 không khớp hoặc vượt giới hạn: {name}")
        verified.add(name.casefold())
    actual = {path.relative_to(root).as_posix().casefold() for path in root.rglob("*")
              if path.is_file() or path.is_symlink()}
    if actual != verified | {"checksums.sha256"} or "manifest_results.json" not in verified:
        raise ValueError("Output thiếu manifest hoặc có tệp ngoài danh sách SHA-256")
    manifest = json.loads((root / "manifest_results.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema") != 1:
        raise ValueError("Phiên bản manifest kết quả không hợp lệ")
    return manifest
