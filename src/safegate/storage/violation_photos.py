"""Optional local snapshots for accepted gate alerts."""

from __future__ import annotations

import logging
from math import ceil, floor, isfinite
from pathlib import Path
from queue import Empty, Full, Queue
from tempfile import TemporaryDirectory
from threading import Event, Thread
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from safegate.storage.evidence import EvidenceStore

if TYPE_CHECKING:
    from typing_extensions import Self

    from safegate.core.gate import GateEvent
    from safegate.vision.tracker import Track

LOG = logging.getLogger(__name__)
PHOTO_TYPES = {"hardhat": "no_hardhat", "safety-vest": "no_vest"}
MAX_PHOTOS = 200
Photo = tuple[Any, int, str]


class ViolationPhotos:
    def __init__(self, root: Path) -> None:
        if root != root.resolve():
            raise ValueError("Thư mục ảnh phải nằm trực tiếp trong dự án")
        self.root = root
        self.queue: Queue[Photo] = Queue(maxsize=4)
        self.stopping = Event()
        self.worker = Thread(target=self._work, name="safegate-photos", daemon=True)

    def __enter__(self) -> Self:
        self.worker.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stopping.set()
        self.worker.join(timeout=3)
        if self.worker.is_alive():
            LOG.warning("Hết thời gian chờ lưu ảnh vi phạm")

    def submit(self, frame: Any, track: Track, event: GateEvent) -> None:
        tags = [tag for ppe, tag in PHOTO_TYPES.items() if ppe in event.decision.missing]
        if not tags or self.stopping.is_set():
            return
        box = track.detection.box
        if not all(isfinite(value) for value in (box.x1, box.y1, box.x2, box.y2)):
            return
        height, width = frame.shape[:2]
        x1, x2 = max(0, floor(box.x1)), min(width, ceil(box.x2))
        y1, y2 = max(0, floor(box.y1)), min(height, ceil(box.y2))
        if x1 >= x2 or y1 >= y2 or (x2 - x1) * (y2 - y1) > 1920 * 1080:
            return
        try:
            if not self.queue.full():
                crop = frame[y1:y2, x1:x2].copy()
                self.queue.put_nowait((crop, track.track_id, "+".join(tags)))
        except (Full, MemoryError):
            LOG.debug("Bỏ qua ảnh vì hàng đợi đang đầy")

    def _save(self, photo: Photo) -> None:
        import cv2

        crop, track_id, tag = photo
        height, width = crop.shape[:2]
        reduced = cv2.resize(crop, (min(width, 18), min(height, 24)), interpolation=cv2.INTER_AREA)
        obscured = cv2.resize(reduced, (width, height), interpolation=cv2.INTER_NEAREST)
        obscured[: (height + 1) // 2] = 0
        with TemporaryDirectory(dir=self.root, prefix=".photo-") as temporary:
            source = EvidenceStore(temporary).save_frame(obscured, track_id)
            source.rename(self.root / f"{source.stem}_{tag}_{uuid4().hex[:8]}.jpg")

    def _work(self) -> None:
        while True:
            try:
                photo = self.queue.get(timeout=.05)
            except Empty:
                if self.stopping.is_set():
                    return
                continue
            try:
                if self.root != self.root.resolve():
                    raise ValueError("Đường dẫn ảnh đã thay đổi")
                self.root.mkdir(parents=True, exist_ok=True)
                if sum(path.is_file() for path in self.root.glob("*.jpg")) < MAX_PHOTOS:
                    self._save(photo)
            except Exception as exc:  # noqa: BLE001 - a failed optional photo must not stop the camera.
                LOG.warning("Không lưu được ảnh vi phạm (%s)", type(exc).__name__)
