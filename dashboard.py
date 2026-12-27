"""Optional Streamlit dashboard for event history."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

try:
    import streamlit as st
except ImportError as exc:  # pragma: no cover - optional UI dependency
    raise SystemExit("Cài dashboard bằng: python -m pip install -e \".[dashboard]\"") from exc

from filelock import Timeout

from safegate.storage.history import read_history
from safegate.vision.settings import (
    MonitorSettings,
    load_settings,
    save_settings,
    settings_revision,
)

st.set_page_config(page_title="SafeGate AI", layout="wide")
st.title("SafeGate AI — Lịch sử PPE")
database = Path(st.sidebar.text_input("SQLite", str(ROOT / "data/safegate.db")))
severity = st.sidebar.selectbox("Mức độ", ["Tất cả", "ok", "warning", "critical", "uncertain"])
limit = st.sidebar.selectbox("Giới hạn lịch sử", [200, 500, 1000])
st.sidebar.button("Làm mới dữ liệu")
try:
    events = read_history(database, limit, None if severity == "Tất cả" else severity)
except (OSError, sqlite3.Error, ValueError) as exc:
    st.info(f"Lịch sử chưa sẵn sàng ({type(exc).__name__}). Kiểm tra đường dẫn/schema SQLite. Cấu hình bên dưới vẫn dùng được.")
    events = []
st.metric("Số event hiển thị", len(events))
st.dataframe(events, width="stretch")
if events:
    st.bar_chart({name: sum(e["severity"] == name for e in events)
                  for name in ("ok", "uncertain", "warning", "critical")})
    st.download_button("Tải lịch sử JSON", json.dumps(events, ensure_ascii=False, indent=2),
                       file_name="safegate_events.json", mime="application/json")

st.header("Cấu hình giám sát web")
st.caption("Lịch sử phía trên chỉ là event demo cổng, không phải thống kê webcam web. Lưu cấu hình rồi khởi động lại web.")
config_path = ROOT / "configs/monitoring.yaml"
try:
    revision = settings_revision(config_path)
    current = load_settings(config_path)
except (OSError, ValueError) as exc:
    st.error(str(exc))
    current = MonitorSettings()
    revision = None
st.session_state.setdefault("monitor_revision", revision)
if st.button("Nạp lại cấu hình từ đĩa"):
    for key in ("monitor_positive", "monitor_negative", "monitor_limb", "monitor_labels",
                "monitor_x1", "monitor_y1", "monitor_x2", "monitor_y2", "monitor_revision"):
        st.session_state.pop(key, None)
    st.rerun()
st.caption("Các thanh dưới đây là ngưỡng bằng chứng; thanh trên web chỉ lọc hộp chưa gắn người. Tăng ngưỡng có thể tăng trạng thái chưa rõ, không bảo đảm accuracy tốt hơn.")
names = {"hardhat": "Mũ bảo hộ", "safety-vest": "Áo bảo hộ", "gloves": "Găng tay", "boots": "Ủng"}
with st.form("monitor_settings"):
    positive = st.slider("Ngưỡng mũ/áo có trang bị", .25, .95, current.positive_confidence, .01, key="monitor_positive")
    negative = st.slider("Ngưỡng lớp thiếu mũ/áo", .25, .95, current.negative_confidence, .01, key="monitor_negative")
    limb = st.slider("Ngưỡng găng tay/ủng", .25, .95, current.limb_confidence, .01, key="monitor_limb")
    labels = st.multiselect("Nhãn giám sát", list(MonitorSettings().monitored), list(current.monitored),
                            format_func=lambda value: names[value], key="monitor_labels")
    st.caption("ROI chuẩn hóa 0–1; chọn người theo tâm chân hộp. Không crop ảnh model, không tăng tốc inference.")
    roi = [st.number_input(name, 0., 1., float(value), .01, key=key)
           for name, key, value in zip(("ROI x1", "ROI y1", "ROI x2", "ROI y2"),
                                      ("monitor_x1", "monitor_y1", "monitor_x2", "monitor_y2"), current.roi, strict=True)]
    if st.form_submit_button("Lưu cấu hình"):
        try:
            settings = MonitorSettings.parse({"positive_confidence": positive, "negative_confidence": negative,
                                              "limb_confidence": limb, "monitored": labels, "roi": roi})
            if st.session_state.monitor_revision is None:
                raise ValueError("Cấu hình trên đĩa lỗi; sửa file và nạp lại trước khi lưu")
            save_settings(config_path, settings, expected_revision=st.session_state.monitor_revision)
            st.session_state.monitor_revision = settings_revision(config_path)
            current = settings
            st.success("Đã lưu. Khởi động lại web; các phiên đang chạy chưa đổi cấu hình.")
        except (ValueError, OSError, Timeout) as exc:
            st.error(str(exc))
st.caption("Sơ đồ ROI (không phải ảnh camera). Số liệu trong form chỉ cập nhật sơ đồ khi bấm lưu/gửi form; web cần restart.")
if 0 <= roi[0] < roi[2] <= 1 and 0 <= roi[1] < roi[3] <= 1:
    from PIL import Image, ImageDraw

    preview = Image.new("RGB", (640, 360), "#101923")
    draw = ImageDraw.Draw(preview)
    draw.rectangle((roi[0] * 639, roi[1] * 359, roi[2] * 639, roi[3] * 359), outline="#79e7bf", width=3)
    st.image(preview, caption="Vùng xanh: vùng giám sát theo tâm chân người")
if not labels:
    st.warning("Không chọn nhãn nào: output PPE bị tắt, không có cảnh báo cho các nhãn đã bỏ chọn.")
st.download_button("Tải cấu hình đang lưu", json.dumps(current.data(), ensure_ascii=False, indent=2),
                   file_name="monitoring.json", mime="application/json")
