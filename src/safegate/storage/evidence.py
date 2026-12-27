"""Small evidence and retention service for the coursework demo."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any


class EvidenceStore:
    def __init__(self, root: str | Path = "data/evidence", retention_days: int = 30) -> None:
        if retention_days < 1:
            raise ValueError("retention_days must be positive")
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.retention_seconds = retention_days * 86400

    def save_frame(self, frame: Any, event_id: int) -> Path:
        """Save an OpenCV frame; import OpenCV only when evidence is used."""
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("OpenCV is required for evidence snapshots") from exc
        path = self.root / f"event_{event_id}_{int(time.time())}.jpg"
        if not cv2.imwrite(str(path), frame):
            raise RuntimeError(f"Cannot write evidence: {path}")
        return path

    @staticmethod
    def checksum(path: str | Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def purge_expired(self, now: float | None = None) -> int:
        cutoff = (time.time() if now is None else now) - self.retention_seconds
        deleted = 0
        for path in self.root.iterdir():
            if (path.is_file() and not path.is_symlink()
                    and path.parent.resolve() == self.root.resolve()
                    and path.stat().st_mtime < cutoff):
                path.unlink()
                deleted += 1
        return deleted
