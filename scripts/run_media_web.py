"""Launch the local image and video PPE inspection page."""
from __future__ import annotations

import argparse
import errno
import json
import logging
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from http.client import HTTPConnection, HTTPException
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
for source in (ROOT, ROOT / "src"):
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))

from safegate.vision.combined_ppe import checked_model
from safegate.vision.detector import PPE_LOG
from safegate.vision.media_web import FrameDetector, create_media_app
from safegate.vision.settings import load_settings
from scripts.run_demo import _photo_model, default_model

LOG = logging.getLogger(__name__)
HOST = "127.0.0.1"


def running_mode(port: int) -> str | None:
    connection = HTTPConnection(HOST, port, timeout=1)
    try:
        connection.request("GET", "/api/status")
        response = connection.getresponse()
        if response.status != 200:
            return None
        status = json.loads(response.read(1024))
        if isinstance(status, dict) and status.get("ready") is True:
            mode = status.get("mode")
            if mode in ("preview", "warnings"):
                return str(mode)
    except (OSError, HTTPException, ValueError):
        pass
    finally:
        connection.close()
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="SafeGate AI web kiểm tra ảnh và video")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--model", help="best.pt hoặc best.onnx đã nhập qua workflow Kaggle")
    group.add_argument("--no-model", action="store_true", help="Chỉ xem ảnh, video")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--telegram", action="store_true", help="Gửi ảnh cảnh báo camera đã che đầu; cần consent và biến môi trường")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/monitoring.yaml")
    parser.add_argument("--debug-ppe", action="store_true", help="Ghi nhật ký nhận diện của từng khung")
    parser.add_argument("--parallel-models", action="store_true", help="Chạy PPE và pose đồng thời cho tệp video")
    parser.add_argument("--limb-ppe", action="store_true", help="Bật suy luận găng tay/ủng theo vùng pose (ứng viên)")
    args = parser.parse_args()
    if args.debug_ppe:
        logging.basicConfig(level=logging.INFO)
        PPE_LOG.setLevel(logging.DEBUG)
    if not 1 <= args.port <= 65535:
        parser.error("--port cần nằm trong khoảng 1–65535")
    with socket.socket() as listener:
        if sys.platform == "win32":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            listener.bind((HOST, args.port))
        except OSError as exc:
            if (exc.errno not in {errno.EADDRINUSE, errno.EACCES}
                    and getattr(exc, "winerror", None) not in {10048, 10013}):
                raise
            if not (args.model or args.no_model or args.debug_ppe or args.parallel_models) and running_mode(args.port) == "warnings":
                print(f"SafeGate đã chạy tại http://{HOST}:{args.port}. Mở địa chỉ này trên trình duyệt.")
                return 0
            LOG.error("Không mở được cổng %s. Thử --port %s hoặc dừng phiên đang dùng cổng này.",
                      args.port, 8766 if args.port != 8766 else 8765)
            return 2
        return serve(args, listener)


def serve(args: argparse.Namespace, listener: socket.socket) -> int:
    try:
        settings = load_settings(getattr(args, "config", ROOT / "configs/monitoring.yaml"))
    except (OSError, ValueError) as exc:
        LOG.error("Không đọc được cấu hình giám sát: %s", exc)
        return 2
    detector = None
    preview_only = False
    weights = None
    pose = None
    if args.model:
        try:
            weights = _photo_model(args.model, allow_pose_pair=True)
            if Path(weights).parent.name == "E3":
                pose = checked_model(ROOT, "ppe_pose_model.json", "models/yolo26n-pose.pt")
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            LOG.error("Không mở được model đã xác minh (%s).", type(exc).__name__)
            return 2
    elif not args.no_model:
        try:
            weights = str(default_model(ROOT))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            LOG.warning("Model webcam chưa sẵn sàng để mở (%s). Trang chạy ở chế độ xem tệp.",
                        type(exc).__name__)
        if weights:
            try:
                pose = checked_model(ROOT, "ppe_pose_model.json", "models/yolo26n-pose.pt")
            except (OSError, ValueError, KeyError, TypeError) as exc:
                preview_only = True
                LOG.warning("Model vùng đầu và người chưa sẵn sàng (%s).", type(exc).__name__)
    with ExitStack() as stack:
        if weights:
            executor = (stack.enter_context(ThreadPoolExecutor(max_workers=1, thread_name_prefix="safegate-ppe"))
                        if pose and args.parallel_models else None)
            try:
                detector = FrameDetector(weights, preview_only=preview_only, pose=pose, ppe_executor=executor)
                detector.settings = settings
                if detector.combined is not None:
                    detector.combined.positive_confidence = detector.settings.positive_confidence
                    detector.combined.negative_confidence = detector.settings.negative_confidence
                if getattr(args, "limb_ppe", False):
                    from safegate.vision.limb_ppe import LimbPPE

                    if detector.combined is None:
                        raise ValueError("Găng tay/ủng cần pose để xác nhận vùng quan sát")
                    limb_weights = checked_model(ROOT, "limb_ppe_model.json",
                                                 "dist/gloves_boots_20261216/cpu_acceptance_20261217/candidate.onnx")
                    detector.combined.limb_ppe = LimbPPE(limb_weights)
                    detector.combined.limb_ppe.confidence = detector.settings.limb_confidence
            except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
                LOG.error("Không nạp được model (%s).", type(exc).__name__)
                return 2
        telegram = None
        if getattr(args, "telegram", False):
            from safegate.telegram_alerts import CameraTelegram

            try:
                telegram = stack.enter_context(CameraTelegram.from_environment())
            except ValueError as exc:
                LOG.error("%s", exc)
                return 2
        app = create_media_app(ROOT / "web" / "media", detector, preview_only=preview_only, telegram=telegram)
        server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=args.port, access_log=False))
        server.run(sockets=[listener])
        return 0 if server.started else 2


if __name__ == "__main__":
    raise SystemExit(main())
