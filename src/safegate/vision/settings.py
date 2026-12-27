"""Validated, startup-only media monitoring settings; defaults preserve behavior."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
from typing import Any

import yaml
from filelock import FileLock

from safegate.pipeline.cloud_artifacts import atomic_json


@dataclass(frozen=True)
class MonitorSettings:
    positive_confidence: float = .35
    negative_confidence: float = .50
    limb_confidence: float = .35
    monitored: tuple[str, ...] = ("hardhat", "safety-vest", "gloves", "boots")
    roi: tuple[float, ...] = (0., 0., 1., 1.)

    @classmethod
    def parse(cls, data: Any) -> MonitorSettings:
        if not isinstance(data, dict) or set(data) - set(cls.__dataclass_fields__):
            raise ValueError("Cấu hình không hợp lệ hoặc có khóa không hỗ trợ")
        thresholds = {}
        for name in ("positive_confidence", "negative_confidence", "limb_confidence"):
            value = data.get(name, getattr(cls(), name))
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not isfinite(value) or not .25 <= value <= .95:
                raise ValueError(f"{name} cần nằm trong [0.25, 0.95]")
            thresholds[name] = float(value)
        labels = data.get("monitored", list(cls().monitored))
        if (not isinstance(labels, (list, tuple)) or any(not isinstance(x, str) for x in labels)
                or len(set(labels)) != len(labels) or set(labels) - set(cls().monitored)):
            raise ValueError("Nhãn giám sát không hợp lệ")
        roi = data.get("roi", list(cls().roi))
        if (not isinstance(roi, (list, tuple)) or len(roi) != 4
                or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x) for x in roi)
                or not 0 <= roi[0] < roi[2] <= 1 or not 0 <= roi[1] < roi[3] <= 1):
            raise ValueError("ROI cần [x1,y1,x2,y2] chuẩn hóa, không rỗng")
        return cls(**thresholds, monitored=tuple(labels), roi=tuple(float(x) for x in roi))

    def data(self) -> dict[str, Any]:
        result = asdict(self)
        result["monitored"] = list(self.monitored)
        result["roi"] = list(self.roi)
        return result


def load_settings(path: Path) -> MonitorSettings:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError("YAML cấu hình không hợp lệ; kiểm tra dấu ngoặc và thụt dòng") from exc
    return MonitorSettings.parse(data)


def settings_revision(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def save_settings(path: Path, settings: MonitorSettings, *, expected_revision: str) -> None:
    validated = MonitorSettings.parse(settings.data())
    with FileLock(str(path) + ".lock", timeout=2):
        if settings_revision(path) != expected_revision:
            raise ValueError("Cấu hình đã thay đổi ở phiên khác. Tải lại dashboard trước khi lưu")
        atomic_json(path, validated.data())