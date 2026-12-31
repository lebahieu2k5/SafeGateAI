"""Opt-in, bounded camera photo alerts. No automatic retry after ambiguous delivery."""
from __future__ import annotations

import hashlib
import logging
import os
import re
from collections import OrderedDict
from io import BytesIO
from queue import Empty, Full, Queue
from threading import Event, Thread
from time import monotonic
from typing import TYPE_CHECKING, Any
from urllib.request import Request, urlopen
from uuid import uuid4

if TYPE_CHECKING:
    from typing_extensions import Self

LOG = logging.getLogger(__name__)
NAMES = {"hardhat": "mũ", "safety-vest": "áo", "gloves": "găng tay", "boots": "ủng"}
GLOBAL_ALERT_INTERVAL_SECONDS = 10


class CameraTelegram:
    def __init__(self, token: str, chat: str, *, cooldown: float = 180.) -> None:
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"-?[0-9]+", chat):
            raise ValueError("Telegram token/chat ID format invalid")
        self.token, self.chat, self.cooldown = token, chat, cooldown
        self.queue: Queue[tuple[bytes, list[float], str]] = Queue(maxsize=4)
        self.seen: OrderedDict[str, float] = OrderedDict()
        self.photos: OrderedDict[str, None] = OrderedDict()
        self.last = -float("inf")
        self.stop = Event()
        self.thread = Thread(target=self._work, daemon=True, name="safegate-telegram")

    @classmethod
    def from_environment(cls) -> CameraTelegram:
        if os.getenv("SAFEGATE_TELEGRAM_PHOTO_CONSENT") != "YES":
            raise ValueError("Set SAFEGATE_TELEGRAM_PHOTO_CONSENT=YES to allow redacted photos to Telegram")
        return cls(os.getenv("SAFEGATE_TELEGRAM_TOKEN", ""), os.getenv("SAFEGATE_TELEGRAM_CHAT_ID", ""))

    def __enter__(self) -> Self:
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop.set()
        self.thread.join(timeout=1)

    def submit(self, payload: bytes, stream: str, people: list[Any]) -> None:
        """Called under the media inference lock, with voted states only."""
        now = monotonic()
        for key, stamp in list(self.seen.items()):
            if now - stamp > 1800:
                self.seen.pop(key, None)
        for person in people:
            missing = sorted(k for k, v in person.states.items() if v == "missing" and k in NAMES)
            if not missing or person.track_id is None:
                continue
            key = f"{stream}:{person.track_id}:{','.join(missing)}"
            prior = self.seen.get(key)
            # Unknown frames do not reset the incident. A new track is globally rate-limited too.
            if (prior is not None and now - prior < self.cooldown) or now - self.last < GLOBAL_ALERT_INTERVAL_SECONDS:
                continue
            caption = f"SafeGate · ID {person.track_id} · Thiếu " + ", ".join(NAMES[k] for k in missing)
            box = person.person.box
            try:
                self.queue.put_nowait((payload, [box.x1, box.y1, box.x2, box.y2], caption))
            except Full:
                return
            self.seen[key] = now
            self.last = now
            while len(self.seen) > 512:
                self.seen.popitem(last=False)

    @staticmethod
    def photo(payload: bytes, box: list[float]) -> bytes:
        from PIL import Image, ImageDraw
        with Image.open(BytesIO(payload)) as source:
            width, height = source.size
            coords = [max(0, min(1, x)) for x in box]
            crop = source.convert("RGB").crop((int(coords[0] * width), int(coords[1] * height),
                                                int(coords[2] * width), int(coords[3] * height)))
            if min(crop.size) < 2:
                raise ValueError("Empty crop")
            crop.thumbnail((640, 640))
            # Mask the full upper half, not just an unreliable face detector box.
            ImageDraw.Draw(crop).rectangle((0, 0, crop.width, (crop.height + 1) // 2), fill="black")
            output = BytesIO()
            crop.save(output, format="JPEG", quality=80)
            return output.getvalue()

    def _send(self, image: bytes, caption: str) -> None:
        boundary = uuid4().hex
        chunks = []
        for name, value in (("chat_id", self.chat), ("caption", caption)):
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        chunks.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="ppe.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode(),
                       image, f'\r\n--{boundary}--\r\n'.encode()])
        request = Request(f"https://api.telegram.org/bot{self.token}/sendPhoto", data=b"".join(chunks),
                          headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
        # Fixed HTTPS Telegram host, never a user-supplied URL.
        with urlopen(request, timeout=8) as response:  # nosec B310
            import json
            if json.loads(response.read(65536)).get("ok") is not True:
                raise RuntimeError("Telegram rejected message")

    def _work(self) -> None:
        while not self.stop.is_set():
            try:
                payload, box, caption = self.queue.get(timeout=.1)
            except Empty:
                continue
            try:
                image = self.photo(payload, box)
                sha = hashlib.sha256(image).hexdigest()
                if sha in self.photos:
                    continue
                # Reserve before send: no resend after a timeout with unknown delivery outcome.
                self.photos[sha] = None
                while len(self.photos) > 512:
                    self.photos.popitem(last=False)
                self._send(image, caption)
            except Exception as exc:  # noqa: BLE001 - optional channel must not stop inference or leak URL/token
                LOG.warning("Telegram photo failed (%s); no automatic retry", type(exc).__name__)
