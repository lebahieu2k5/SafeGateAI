"""Render downloadable PPE results from local image and video files."""
from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from math import isfinite
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, Any

from safegate.core.geometry import Box
from safegate.vision.ppe_warnings import PersonWarning, WarningTracker

if TYPE_CHECKING:
    from safegate.vision.media_web import Inspection

IMAGE_TYPES = {"jpg", "jpeg", "png", "webp"}
VIDEO_TYPES = {"mp4", "webm", "mov"}
MAX_UPLOAD = 150 * 1024 * 1024
MAX_EXPORT = 512 * 1024 * 1024
MAX_TIMELINE_SECONDS = 60
MAX_TIMELINE_BYTES = 8 * 1024 * 1024


def xyxy(box: Box) -> list[float]:
    return [box.x1, box.y1, box.x2, box.y2]


def inspection_data(result: Inspection, people: list[PersonWarning]) -> dict[str, Any]:
    return {"boxes": result.boxes, "people": [
        {"box": xyxy(item.person.box), "states": item.states,
         "regions": {kind: xyxy(region) for kind, region in item.regions.items() if region.area > 0},
         **({"track_id": item.track_id} if item.track_id is not None else {})} for item in people
    ]}


def draw_inspection(frame: Any, result: Inspection) -> None:
    import cv2

    height, width = frame.shape[:2]

    def draw(box: Box, label: str, color: tuple[int, int, int]) -> None:
        x1, y1 = round(box.x1 * (width - 1)), round(box.y1 * (height - 1))
        x2, y2 = round(box.x2 * (width - 1)), round(box.y2 * (height - 1))
        scale = max(.32, width / 1500)
        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        base = max(th + 2, y1 - baseline - 2)
        left = min(x1, max(0, width - tw - 6))
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.rectangle(frame, (left, base - th - 2), (left + tw + 5, base + baseline), color, -1)
        cv2.putText(frame, label, (left + 2, base), cv2.FONT_HERSHEY_SIMPLEX,
                    scale, (15, 20, 20), 1, cv2.LINE_AA)

    for item in result.boxes:
        helmet = item["kind"] == "helmet"
        label = {"helmet": "Mu", "vest": "Ao", "gloves": "Gang tay", "boots": "Ung"}.get(item["kind"], item["kind"])
        color = (191, 231, 121) if helmet else (117, 189, 247)
        draw(Box(*item["box"]), f'{label} {item["score"]:.0%}', color)
    for person in result.people:
        limbs = [name for kind, name in (("gloves", "gang tay"), ("boots", "ung"))
                 if person.states.get(kind) == "missing"]
        if limbs:
            draw(person.person.box, "Thieu " + " + ".join(limbs), (120, 108, 255))
        missing = [kind for kind in ("hardhat", "safety-vest") if person.states.get(kind) == "missing"]
        if len(missing) == 2:
            draw(person.person.box, "Thieu mu + ao", (120, 108, 255))
        elif missing and missing[0] in person.regions:
            label = "Thieu mu" if missing[0] == "hardhat" else "Thieu ao"
            draw(person.regions[missing[0]], label, (120, 108, 255))


def export_media(source: Path, output: Path, inspect: Callable[[Any, bool], Inspection],
                 cancelled: Callable[[], bool], *, scans_per_second: int = 4) -> None:
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    if output.suffix == ".png":
        try:
            with Image.open(source, formats=("JPEG", "PNG", "WEBP")) as image:
                oriented = ImageOps.exif_transpose(image)
                oriented.thumbnail((1280, 1280))
                frame = cv2.cvtColor(np.asarray(oriented.convert("RGB")), cv2.COLOR_RGB2BGR)
        except (OSError, Image.DecompressionBombError) as exc:
            raise ValueError("Không đọc được ảnh.") from exc
        draw_inspection(frame, inspect(frame, True))
        if not cv2.imwrite(str(output), frame):
            raise ValueError("Không tạo được ảnh kết quả.")
        return

    capture = cv2.VideoCapture(str(source))
    writer = None
    tracker = WarningTracker(video_file=True)
    expires = monotonic() + 30 * 60
    timeline = output.suffix == ".json"
    samples: list[str] = []
    timeline_bytes = 0
    last_stamp = -1.
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        ok, frame = capture.read()
        if not ok or not isfinite(fps) or fps <= 0 or fps > 240:
            raise ValueError("Không đọc được video hoặc tốc độ khung hình không hợp lệ.")
        first_pts = capture.get(cv2.CAP_PROP_POS_MSEC) if timeline else 0.
        height, width = frame.shape[:2]
        scale = min(1., 640 / max(width, height))
        size = (max(2, round(width * scale / 2) * 2), max(2, round(height * scale / 2) * 2))
        if not timeline:
            writer = cv2.VideoWriter(str(output), cv2.VideoWriter.fourcc(*"VP80"), fps, size)
            if not writer.isOpened():
                raise ValueError("Máy này chưa hỗ trợ xuất video WebM.")
        step = max(1, round(fps / scans_per_second))
        index = 0
        while ok:
            if cancelled():
                raise ValueError("Đã dừng xuất video.")
            if monotonic() >= expires or (writer is not None and index % step == 0
                                          and output.stat().st_size > MAX_EXPORT):
                raise ValueError("Video vượt giới hạn thời gian xử lý hoặc dung lượng xuất.")
            if timeline and index / fps >= MAX_TIMELINE_SECONDS:
                raise ValueError("Quét trước hỗ trợ video tối đa 60 giây.")
            sampled = index % step == 0
            if (writer is not None or sampled) and frame.shape[1::-1] != size:
                frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            if sampled:
                stamp = index / fps
                if timeline:
                    pts = (capture.get(cv2.CAP_PROP_POS_MSEC) - first_pts) / 1000
                    if isfinite(pts) and pts > last_stamp and pts >= 0:
                        stamp = pts
                    elif stamp <= last_stamp:
                        stamp = last_stamp + step / fps
                    last_stamp = stamp
                result = inspect(frame, False)
                result = replace(result, people=tracker.update(result.people, stamp))
                if timeline:
                    sample = json.dumps({"at": stamp, **inspection_data(result, result.people)}, separators=(",", ":"))
                    timeline_bytes += len(sample) + 1
                    if timeline_bytes > MAX_TIMELINE_BYTES:
                        raise ValueError("Kết quả quét trước vượt dung lượng cho phép.")
                    samples.append(sample)
            if writer is not None:
                draw_inspection(frame, result)
                writer.write(frame)
            index += 1
            ok, frame = capture.read()
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    if timeline:
        output.write_text('{"frames":[' + ",".join(samples) + ']}', encoding="utf-8")
    elif not 0 < output.stat().st_size <= MAX_EXPORT:
        raise ValueError("Không tạo được video kết quả trong giới hạn dung lượng.")
