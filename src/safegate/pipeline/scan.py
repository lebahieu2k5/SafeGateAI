from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path

from .common import safe_extract_zip, sha256

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def scan_inbox(inbox: Path, manifest_path: Path) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    temp = manifest_path.parent / "_pipeline_extract"
    extracted_roots: list[Path] = []
    for archive in inbox.rglob("*.zip"):
        extracted = temp / archive.stem
        safe_extract_zip(archive, extracted)
        extracted_roots.append(extracted)
    for split in ("train_pool", "gold"):
        roots = [inbox / split]
        roots.extend(root / split for root in extracted_roots)
        for root in roots:
            if not root.exists():
                continue
            for image in sorted(p for p in root.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES):
                label = image.with_suffix(".txt")
                if not label.exists():
                    label = root / "labels" / f"{image.stem}.txt"
                rows.append({"path": str(image), "split": split, "sha256": sha256(image),
                             "bytes": image.stat().st_size, "label_path": str(label) if label.exists() else "",
                             "label_count": len(label.read_text(encoding="utf-8").splitlines()) if label.exists() else 0,
                             "source": "inbox", "format": "yolo" if label.exists() else "unlabeled",
                             "imported_at": datetime.now(timezone.utc).isoformat()})
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["path", "split", "sha256", "bytes", "label_path", "label_count", "source", "format", "imported_at"]
    with manifest_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    return {"images": len(rows), "unlabeled": sum(not r["label_path"] for r in rows), "manifest": str(manifest_path)}
