"""Detector adapters. Heavy dependencies are imported only when used."""

from __future__ import annotations

import logging
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, ClassVar

from safegate.core.geometry import Box
from safegate.core.ppe import PPE_REGION, Detection, relative_region

PPE_LOG = logging.getLogger("safegate.ppe")
FRAME_ID: ContextVar[int | None] = ContextVar("ppe_frame_id", default=None)


@dataclass(frozen=True)
class PersonDetection:
    box: Box
    confidence: float
    detections: tuple[Detection, ...]
    uncertain_ppe: frozenset[str] = frozenset()


class NullDetector:
    """Safe fallback for UI/pipeline testing without a model."""

    names: ClassVar[dict[int, str]] = {}

    def predict(self, frame: Any) -> list[PersonDetection]:
        return []


class UltralyticsDetector:
    """Run a YOLO model and normalize its output for SafeGate."""

    def __init__(self, weights: str | Path, confidence: float = 0.35,
                 iou: float = 0.50, image_size: int = 416,
                 device: str = "cpu") -> None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise RuntimeError(
                "Install vision extras first: python -m pip install -e '.[vision]'"
            ) from exc
        if not Path(weights).is_file():
            raise FileNotFoundError(f"Model not found: {weights}")
        self.model = YOLO(str(weights))
        self.onnx = Path(weights).suffix.lower() == ".onnx"
        self.fixed_input_size = self._onnx_input_size(weights) if self.onnx else None
        self.confidence = confidence
        self.iou = iou
        self.image_size = image_size
        self.device = device
        self.names = {int(key): str(value) for key, value in self.model.names.items()}

    @staticmethod
    def _onnx_input_size(weights: str | Path) -> tuple[int, int] | None:
        import onnx

        graph = onnx.load(str(weights), load_external_data=False).graph
        shape = graph.input[0].type.tensor_type.shape.dim
        if len(shape) == 4 and shape[2].dim_value > 0 and shape[3].dim_value > 0:
            return shape[2].dim_value, shape[3].dim_value
        return None

    def predict(self, frame: Any) -> list[PersonDetection]:
        return self.associate(self.detect(frame))

    @staticmethod
    def associate(raw: list[Detection]) -> list[PersonDetection]:
        persons = [(item.box, item.confidence) for item in raw if item.label == "person"]
        associated: list[list[Detection]] = [[] for _ in persons]
        for item in sorted((item for item in raw if item.label != "person"),
                           key=lambda detection: detection.label != "head"):
            candidates = (index for index, (box, _) in enumerate(persons)
                          if _belongs_to_person(item.box, box))
            owner = min(
                candidates,
                key=lambda index: _association_score(item, persons[index][0], associated[index]),
                default=None,
            )
            if owner is not None:
                associated[owner].append(item)
        return [PersonDetection(box, confidence, tuple(items))
                for (box, confidence), items in zip(persons, associated, strict=True)]

    def detect(self, frame: Any, *, confidence: float | None = None,
               image_size: int | None = None) -> list[Detection]:
        """Return model boxes before association with people."""
        size = self.image_size if image_size is None else image_size
        # End-to-end ONNX exports can require more grid cells than a small or
        # rectangular crop provides to their fixed TopK operation.
        shape_options: dict[str, Any] = {"rect": False} if self.onnx else {}
        debug = PPE_LOG.isEnabledFor(logging.DEBUG)
        start = perf_counter() if debug else 0.
        results = self.model.predict(
            frame, conf=self.confidence if confidence is None else confidence, iou=self.iou,
            imgsz=(self.fixed_input_size or max(320, size)) if self.onnx else size,
            device=self.device, verbose=False, **shape_options,
        )
        if not results:
            return []
        result = results[0]
        boxes = result.boxes
        if boxes is None:
            return []
        names = getattr(result, "names", self.names)
        class_ids = boxes.cls.tolist()
        detections = [Detection(names.get(int(cls), str(int(cls))), Box(*map(float, xyxy)), float(conf))
                      for xyxy, cls, conf in zip(boxes.xyxy.tolist(), class_ids,
                                                 boxes.conf.tolist(), strict=True)]
        if debug:
            elapsed = max(perf_counter() - start, 1e-9)
            PPE_LOG.debug("frame=%s detection_count=%d scan_shape=%s inference_ms=%.2f inference_fps=%.2f boxes=%s",
                          FRAME_ID.get(), len(detections), frame.shape[:2], elapsed * 1000, 1 / elapsed,
                          [(int(cls), d.label, round(d.confidence, 3), d.box)
                           for cls, d in zip(class_ids, detections, strict=True)])
        return detections


def _association_score(item: Detection, person: Box, assigned: list[Detection]) -> tuple[float, float]:
    region_label = "hardhat" if item.label == "head" else item.label
    region = relative_region(person, region_label) if region_label in PPE_REGION else person
    overlap = 0.0
    if item.label == "hardhat":
        overlap = max((head.box.intersection_over_area(item.box)
                       for head in assigned if head.label == "head"), default=0.0)
    dx = (item.box.x1 + item.box.x2 - region.x1 - region.x2) / max(person.width, 1.0)
    dy = (item.box.y1 + item.box.y2 - region.y1 - region.y2) / max(person.height, 1.0)
    return -overlap, dx * dx + dy * dy


def _belongs_to_person(ppe_box: Box, person_box: Box) -> bool:
    """Associate PPE with a person using center-in-box and tolerance."""
    center_x = (ppe_box.x1 + ppe_box.x2) / 2
    center_y = (ppe_box.y1 + ppe_box.y2) / 2
    margin_x = person_box.width * 0.10
    margin_y = person_box.height * 0.10
    return (person_box.x1 - margin_x <= center_x <= person_box.x2 + margin_x
            and person_box.y1 - margin_y <= center_y <= person_box.y2 + margin_y)
