"""Local PPE inspection for images and sampled video frames."""
from __future__ import annotations

import logging
from asyncio import CancelledError, create_task, sleep
from collections import OrderedDict
from concurrent.futures import Executor
from contextlib import suppress
from dataclasses import dataclass
from io import BytesIO
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock
from time import monotonic, monotonic_ns
from typing import Any, Literal, Protocol
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import Receive, Scope, Send

from safegate.core.geometry import Box
from safegate.vision.combined_ppe import CombinedPPE
from safegate.vision.detector import (
    FRAME_ID,
    PPE_LOG,
    PersonDetection,
    UltralyticsDetector,
)
from safegate.vision.media_export import (
    IMAGE_TYPES,
    MAX_UPLOAD,
    VIDEO_TYPES,
    export_media,
    inspection_data,
    xyxy,
)
from safegate.vision.ppe_warnings import PersonWarning, WarningTracker, inspect_people
from safegate.vision.settings import MonitorSettings, load_settings

MAX_JPEG_BYTES = 2 * 1024 * 1024
MAX_SIDE = 1280
PPE = {"helmet": "helmet", "hardhat": "helmet", "safety-vest": "vest", "safety_vest": "vest",
       "gloves": "gloves", "boots": "boots"}


@dataclass
class Inspection:
    boxes: list[dict[str, Any]]
    people: list[PersonWarning]


class Inspector(Protocol):
    def inspect(self, payload: bytes, confidence: float, *, still: bool = True) -> Inspection: ...


class FrameDetector:
    settings: MonitorSettings = MonitorSettings()
    def __init__(self, weights: str, *, preview_only: bool = False, pose: Path | None = None,
                 ppe_executor: Executor | None = None) -> None:
        self.detector = UltralyticsDetector(weights, image_size=416, device="cpu") if pose is None else None
        self.combined = CombinedPPE(Path(weights), pose, ppe_executor=ppe_executor) if pose is not None else None
        self.preview_only = preview_only

    def update_settings(self, settings: MonitorSettings) -> None:
        if self.combined is not None:
            self.combined.positive_confidence = settings.positive_confidence
            self.combined.negative_confidence = settings.negative_confidence
            if self.combined.limb_ppe is not None:
                self.combined.limb_ppe.confidence = settings.limb_confidence
        self.settings = settings

    def inspect(self, payload: bytes, confidence: float, *, still: bool = True,
                detailed: bool = False, camera: bool = False) -> Inspection:
        import cv2
        import numpy as np
        from PIL import Image

        try:
            with Image.open(BytesIO(payload), formats=("JPEG",)) as image:
                if not (0 < image.width <= MAX_SIDE and 0 < image.height <= MAX_SIDE):
                    raise ValueError("Khung ảnh vượt kích thước cho phép.")
        except (OSError, Image.DecompressionBombError) as exc:
            raise ValueError("Khung ảnh JPEG không hợp lệ.") from exc
        frame = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8),
                             cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if frame is None:
            raise ValueError("Không đọc được khung ảnh.")
        if camera:
            return self.inspect_frame(frame, confidence, still=False, camera=True)
        return self.inspect_frame(frame, confidence, still=still, detailed=detailed)

    def inspect_frame(self, frame: Any, confidence: float, *,
                      still: bool, detailed: bool = False, camera: bool = False) -> Inspection:
        height, width = frame.shape[:2]
        settings = getattr(self, "settings", MonitorSettings())
        if self.combined is not None:
            self.combined.confidence = confidence
            predictions, associated = self.combined.predictions(frame, still=still, detailed=detailed, camera=camera)
            limb = getattr(self.combined, "limb_ppe", None)
            if limb is not None:
                extra, associated = limb.predictions(frame, associated)
                predictions.extend(extra)
        elif self.detector is not None:
            self.detector.confidence = confidence
            predictions = self.detector.detect(frame)
            associated = [] if self.preview_only else self.detector.associate(predictions)
        else:
            raise RuntimeError("Chưa khởi tạo bộ nhận diện PPE.")
        boxes = []
        raw = [item for item in predictions if all(isfinite(n) for n in (
            item.box.x1, item.box.y1, item.box.x2, item.box.y2, item.confidence,
        ))]
        for detection in raw:
            kind = PPE.get(detection.label.lower())
            internal = {"helmet": "hardhat", "vest": "safety-vest", "gloves": "gloves", "boots": "boots"}.get(kind or "")
            if kind is None or internal not in settings.monitored:
                continue
            box = normalize(detection.box, width, height)
            x1, y1, x2, y2 = settings.roi
            if not (x1 <= (box.x1 + box.x2) / 2 <= x2 and y1 <= (box.y1 + box.y2) / 2 <= y2):
                continue
            if box.area > 0:
                boxes.append({"kind": kind, "score": round(detection.confidence, 3), "box": xyxy(box)})
        people = []
        for warning in inspect_people(associated, pose=self.combined is not None):
            person = warning.person
            box = normalize(person.box, width, height)
            x1, y1, x2, y2 = settings.roi
            if not (x1 <= (box.x1 + box.x2) / 2 <= x2 and y1 <= box.y2 <= y2):
                continue
            if box.area > 0:
                people.append(PersonWarning(PersonDetection(box, person.confidence, ()),
                                            {k: v for k, v in warning.states.items() if k in settings.monitored}, {
                                                kind: normalize(region, width, height)
                                                for kind, region in warning.regions.items() if kind in settings.monitored
                                            }))
        return Inspection(boxes, people)


def normalize(box: Box, width: int, height: int) -> Box:
    return Box(*(max(0., min(1., value / dimension)) for value, dimension in
                 zip(xyxy(box), (width, height, width, height), strict=True)))


class ExportResponse(FileResponse):
    def __init__(self, path: Path, scratch: TemporaryDirectory[str]) -> None:
        super().__init__(path, filename=path.name, headers={"Cache-Control": "no-store"})
        self.scratch = scratch

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await run_in_threadpool(self.scratch.cleanup)


def create_media_app(static: Path, detector: Inspector | None = None, *,
                     preview_only: bool = False, telegram: Any = None,
                     config_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="SafeGate AI · Kiểm tra PPE",
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])
    lock = Lock()
    export_lock = Lock()
    active_settings = detector.settings if isinstance(detector, FrameDetector) else MonitorSettings()
    sessions: OrderedDict[UUID, tuple[float, WarningTracker, int | None]] = OrderedDict()
    app.mount("/assets", StaticFiles(directory=static), name="assets")

    @app.middleware("http")
    async def fresh_assets(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        if request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(static / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        mode = "inactive" if detector is None else "preview" if preview_only else "warnings"
        details: dict[str, bool | str] = {"ready": detector is not None, "mode": mode}
        if isinstance(detector, FrameDetector) and detector.combined is not None:
            details["pose_verification"] = True
        return details

    @app.get("/api/monitoring")
    async def monitoring(response: Response) -> dict[str, Any]:
        nonlocal active_settings
        response.headers["Cache-Control"] = "no-store"
        warning = None
        if config_path is not None:
            deadline = monotonic() + 3.
            while not lock.acquire(blocking=False):
                if monotonic() >= deadline:
                    warning = "Web đang nhận diện. Tải lại trang để thử áp dụng cấu hình mới."
                    break
                await sleep(.02)
            if warning is None:
                try:
                    saved = await run_in_threadpool(load_settings, config_path)
                    if saved != active_settings:
                        if export_lock.locked():
                            warning = "Web đang xử lý tệp. Tải lại trang sau khi xử lý xong để áp dụng cấu hình mới."
                        else:
                            if isinstance(detector, FrameDetector):
                                detector.update_settings(saved)
                            active_settings = saved
                            sessions.clear()
                except (OSError, ValueError):
                    warning = "Không đọc được cấu hình mới. Web đang dùng cấu hình hợp lệ trước đó."
                finally:
                    lock.release()
        return {"monitoring": active_settings.data(), "restart_required_for_changes": config_path is None,
                **({"reload_warning": warning} if warning else {})}

    @app.post("/api/detect")
    async def detect(request: Request, confidence: float = Query(.35, ge=.05, le=.95),
                     stream_id: UUID | None = None,
                     timestamp: float | None = Query(None, ge=0, allow_inf_nan=False),
                     frame_id: int | None = Query(None, ge=1),
                     capture_timestamp: float | None = Query(None, ge=0, allow_inf_nan=False),
                     scan: Literal["auto", "detail"] = "auto", camera: bool = False) -> Any:
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            raise HTTPException(403, "Chỉ nhận yêu cầu từ trang SafeGate cục bộ.")
        if detector is None:
            raise HTTPException(503, "Chưa có model PPE đã xác minh.")
        if request.headers.get("content-type") != "image/jpeg":
            raise HTTPException(415, "Chỉ nhận khung ảnh JPEG.")
        if (stream_id is None) != (timestamp is None) or (camera and stream_id is None):
            raise HTTPException(422, "Video và camera cần mã phiên và thời điểm khung hình.")
        if (frame_id is None) != (capture_timestamp is None) or (frame_id is not None and stream_id is None):
            raise HTTPException(422, "Mã khung và thời điểm lấy khung cần được gửi cùng phiên video.")
        if not lock.acquire(blocking=False):
            raise HTTPException(429, "Đang xử lý một khung hình khác.")
        trace = FRAME_ID.set(monotonic_ns()) if PPE_LOG.isEnabledFor(logging.DEBUG) else None
        started = monotonic() if trace is not None else 0.
        try:
            previous = sessions.get(stream_id) if stream_id is not None else None
            if previous is not None and monotonic() - previous[0] > 180:
                previous = None
            if previous is not None and frame_id is not None and timestamp is not None:
                prior_time = previous[1].last_time
                prior_id = previous[2]
                if (prior_id is not None and frame_id <= prior_id) or (prior_time is not None and timestamp <= prior_time):
                    raise HTTPException(409, "Khung hình trùng hoặc đến sai thứ tự.")
            payload = bytearray()
            async for chunk in request.stream():
                if len(payload) + len(chunk) > MAX_JPEG_BYTES:
                    raise HTTPException(413, "Khung ảnh vượt dung lượng cho phép.")
                payload.extend(chunk)
            still = stream_id is None
            if camera and isinstance(detector, FrameDetector):
                result = await run_in_threadpool(detector.inspect, bytes(payload), confidence,
                                                 still=False, camera=True)
            elif still and scan == "detail" and isinstance(detector, FrameDetector):
                result = await run_in_threadpool(detector.inspect, bytes(payload), confidence, detailed=True)
            else:
                result = await run_in_threadpool(detector.inspect, bytes(payload), confidence, still=still)
            people = result.people
            if stream_id is not None and timestamp is not None:
                now = monotonic()
                tracker = previous[1] if previous else WarningTracker(video_file=not camera)
                people = tracker.update(people, timestamp)
                sessions[stream_id] = (now, tracker, frame_id if frame_id is not None else previous[2] if previous else None)
                sessions.move_to_end(stream_id)
                if len(sessions) > 12:
                    sessions.popitem(last=False)
            if camera and telegram is not None and stream_id is not None:
                telegram.submit(bytes(payload), str(stream_id), people)
            if trace is not None:
                PPE_LOG.debug("frame=%s mode=%s response_ms=%.2f persons=%d ppe_status=%s",
                              FRAME_ID.get(), "camera" if camera else "image" if still else "video",
                              (monotonic() - started) * 1000, len(people), [item.states for item in people])
            return {**inspection_data(result, people), **({"frame": {"stream_id": str(stream_id), "frame_id": frame_id,
                            "timestamp": timestamp, "capture_timestamp": capture_timestamp}}
                  if frame_id is not None else {})}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            if trace is not None:
                FRAME_ID.reset(trace)
            lock.release()

    @app.post("/api/export")
    async def export(request: Request, extension: str,
                     confidence: float = Query(.35, ge=.05, le=.95),
                     scan: Literal["auto", "detail"] = "auto",
                     output_mode: Literal["media", "timeline"] = "media") -> FileResponse:
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            raise HTTPException(403, "Chỉ nhận yêu cầu từ trang SafeGate cục bộ.")
        if extension not in IMAGE_TYPES | VIDEO_TYPES:
            raise HTTPException(415, "Định dạng tệp chưa hỗ trợ.")
        if output_mode == "timeline" and extension not in VIDEO_TYPES:
            raise HTTPException(415, "Quét trước chỉ hỗ trợ tệp video.")
        if not isinstance(detector, FrameDetector):
            raise HTTPException(503, "Chưa có model PPE sẵn sàng.")
        if not export_lock.acquire(blocking=False):
            raise HTTPException(429, "SafeGate đang xuất một tệp khác.")
        scratch = None
        sent = False
        cancelled = Event()

        def inspect_frame(frame: Any, still: bool) -> Inspection:
            with lock:
                if cancelled.is_set():
                    raise ValueError("Đã dừng xuất tệp.")
                return detector.inspect_frame(frame, confidence, still=still, detailed=scan == "detail")

        async def watch_disconnect() -> None:
            while not await request.is_disconnected():
                await sleep(.25)
            cancelled.set()

        try:
            scratch = TemporaryDirectory(prefix="safegate-export-")
            folder = Path(scratch.name)
            source = folder / ("input." + extension)
            output = folder / ("timeline.json" if output_mode == "timeline" else
                               "result.png" if extension in IMAGE_TYPES else "result.webm")
            length = 0
            with source.open("wb") as stream:
                async for chunk in request.stream():
                    length += len(chunk)
                    if length > MAX_UPLOAD:
                        raise HTTPException(413, "Mỗi tệp tối đa 150 MB.")
                    await run_in_threadpool(stream.write, chunk)
            if not length:
                raise HTTPException(422, "Tệp rỗng.")
            watcher = create_task(watch_disconnect())
            try:
                await run_in_threadpool(export_media, source, output, inspect_frame, cancelled.is_set,
                                        scans_per_second=8 if scan == "detail" else 4)
            finally:
                watcher.cancel()
                with suppress(CancelledError):
                    await watcher
            response = ExportResponse(output, scratch)
            sent = True
            return response
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        finally:
            export_lock.release()
            if scratch is not None and not sent:
                await run_in_threadpool(scratch.cleanup)

    return app
