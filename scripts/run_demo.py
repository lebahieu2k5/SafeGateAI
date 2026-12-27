"""Run SafeGate AI on a video file, webcam, or phone-camera URL."""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

# Allow ``python scripts/run_demo.py`` from a source checkout without installing
# the package first. Installed environments continue to use normal imports.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from safegate.core.geometry import Point
from safegate.pipeline.cloud_artifacts import (
    FOUR_CLASS_PPE_DATASET,
    FOUR_CLASS_PPE_NAMES,
    KAGGLE_MODELS,
    LEGACY_PPE_DATASET,
    LEGACY_PPE_NAMES,
)
from safegate.vision.combined_ppe import CombinedPPE, checked_model
from safegate.vision.detector import PPE_LOG
from safegate.vision.pipeline import DemoPipeline

LOGGER = logging.getLogger(__name__)


def _photo_model(value: str | None, *, root: Path | None = None, allow_pose_pair: bool = False) -> str:
    root = ROOT if root is None else root
    if not value:
        raise ValueError("Cần --model đã xác minh")
    source = Path(value).absolute()
    model = source.resolve()
    package = model.parent.parent
    run = package.parent
    if (source != model or run.parent != root / "data/cloud_results"
            or package.name != "safegate-results" or model.parent.name not in KAGGLE_MODELS
            or model.name not in {"best.pt", "best.onnx"} or not model.is_file()):
        raise ValueError("Dùng best.pt hoặc best.onnx từ phiên Kaggle đã nhập vào data/cloud_results")
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.import_results import verify_run

    manifest = verify_run(package, root, run.name)
    if manifest.get("synthetic") is not False:
        raise ValueError("Cần model huấn luyện từ dữ liệu thật")
    if model.parent.name == "E3" and (
        manifest.get("smoke") is not False
        or manifest["results"]["E3"].get("completed") is not True
    ):
        raise ValueError("YOLO26n cần kết quả của phiên huấn luyện hoàn tất")
    pose_ppe_sources = {LEGACY_PPE_DATASET: LEGACY_PPE_NAMES, FOUR_CLASS_PPE_DATASET: FOUR_CLASS_PPE_NAMES}
    if (allow_pose_pair and model.parent.name == "E3"
            and tuple(manifest["classes"]) == pose_ppe_sources.get(str(manifest.get("legacy_ppe")))):
        return str(model)
    if not {"person", "head", "hardhat", "safety-vest"}.issubset(manifest["classes"]):
        raise ValueError("Model cần các lớp person, head, hardhat và safety-vest")
    return str(model)


def default_model(root: Path) -> Path:
    record_name = "media_web_model.json"
    record = json.loads((root / "configs" / record_name).read_text(encoding="utf-8"))
    filename = record["file"]
    if record.get("scope") == "local-yolo26n-preview":
        return checked_model(root, record_name, "data/kaggle_results/ppe_train_yl26n/best.onnx")
    if record.get("scope") == "local-yolo26n-four-class":
        return checked_model(root, record_name, "data/kaggle_results/ppe_train_yolo26n/best.onnx")
    if re.fullmatch(r"data/cloud_results/[0-9a-f]{12}/safegate-results/E3/best\.onnx", filename):
        weights = checked_model(root, record_name, filename)
        return Path(_photo_model(str(weights), root=root, allow_pose_pair=True))
    return checked_model(root, record_name, "data/kaggle_results/ppe_train/best.pt")


def main() -> int:
    parser = argparse.ArgumentParser(description="SafeGate AI CPU demo")
    parser.add_argument("--source", default="0", help="0, video path, or phone camera URL")
    parser.add_argument("--model", default=None, help="YOLO .pt/.onnx model; omit for smoke test")
    parser.add_argument("--db", default="data/safegate.db", help="SQLite path; use --db '' to disable")
    parser.add_argument("--no-display", action="store_true")
    parser.add_argument("--no-sound", action="store_true")
    parser.add_argument("--max-frames", type=int, default=None)
    parser.add_argument("--debug-ppe", action="store_true", help="Ghi nhật ký nhận diện của từng khung")
    parser.add_argument("--save-violations", action="store_true",
                        help="Lưu ảnh đã che phần đầu khi thiếu mũ hoặc áo bảo hộ")
    parser.add_argument("--ppe-warnings", action="store_true",
                        help="Hiện cảnh báo đỏ thiếu mũ hoặc áo theo từng người")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.debug_ppe:
        PPE_LOG.setLevel(logging.DEBUG)
    combined = None
    if args.ppe_warnings and not args.model and not args.save_violations:
        try:
            ppe = default_model(ROOT)
            pose = checked_model(ROOT, "ppe_pose_model.json", "models/yolo26n-pose.pt")
            combined = CombinedPPE(ppe, pose)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            LOGGER.error("Không mở được model mặc định cho cảnh báo (%s).", type(exc).__name__)
            return 2
    elif args.save_violations or args.ppe_warnings:
        try:
            args.model = _photo_model(args.model, allow_pose_pair=args.ppe_warnings)
            if args.ppe_warnings and Path(args.model).parent.name == "E3":
                pose = checked_model(ROOT, "ppe_pose_model.json", "models/yolo26n-pose.pt")
                combined = CombinedPPE(Path(args.model), pose)
        except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
            LOGGER.error("Kiểm tra model, checksum và hồ sơ Kaggle (%s)",
                         str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
            return 2
    pipeline = DemoPipeline(
        args.source, None if combined is not None else args.model,
        ["hardhat", "safety-vest"] if args.ppe_warnings else ["hardhat", "safety-vest", "gloves"],
        (Point(400, 700), Point(1500, 700)),
        database=args.db or None,
        sound=not args.no_sound,
    )
    if args.ppe_warnings:
        pipeline.ppe_warnings = True
        if combined is not None:
            pipeline.detector = combined
    if args.save_violations:
        from safegate.storage.violation_photos import ViolationPhotos

        try:
            photos = ViolationPhotos(ROOT / "dist/ppe_evidence")
        except (ValueError, OSError, RuntimeError) as exc:
            LOGGER.error("Không thể mở thư mục lưu ảnh (%s)", type(exc).__name__)
            return 2
        with photos:
            pipeline.on_violation = photos.submit
            pipeline.run(display=not args.no_display, max_frames=args.max_frames)
    else:
        pipeline.run(display=not args.no_display, max_frames=args.max_frames)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
