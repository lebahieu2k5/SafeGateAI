# Bản đồ mã SafeGate AI

Số dòng vật lý được đếm bằng `Path.read_text().splitlines()`. Cột phụ thuộc liệt kê import Python trong repo, kể cả import trì hoãn.

| Tệp | Dòng | Phụ thuộc nội bộ |
|---|---:|---|
| `dashboard.py` | 25 | safegate.storage.sqlite |
| `notebooks/colab_train.py` | 41 | — |
| `notebooks/kaggle_train_sh17.ipynb` | 15 | scripts/map_classes.py (hướng dẫn trong notebook) |
| `scripts/auto_pipeline.py` | 97 | safegate.pipeline.common, safegate.pipeline.package, safegate.pipeline.report, safegate.pipeline.scan, safegate.pipeline.split, safegate.pipeline.validate |
| `scripts/benchmark_inference.py` | 64 | — |
| `scripts/check_dataset.py` | 61 | — |
| `scripts/evaluate.py` | 40 | — |
| `scripts/evaluate_events.py` | 48 | — |
| `scripts/make_synthetic_dataset.py` | 65 | safegate.pipeline.common |
| `scripts/make_test_video.py` | 41 | — |
| `scripts/map_classes.py` | 187 | — |
| `scripts/package_kaggle.py` | 24 | safegate.pipeline.package |
| `scripts/prepare_dataset.py` | 119 | — |
| `scripts/run_api.py` | 25 | — |
| `scripts/run_demo.py` | 42 | safegate.core.geometry, safegate.vision.pipeline |
| `scripts/train.py` | 36 | — |
| `src/safegate/__init__.py` | 3 | — |
| `src/safegate/alerts.py` | 42 | safegate.core.gate |
| `src/safegate/api/__init__.py` | 1 | — |
| `src/safegate/api/app.py` | 46 | safegate.storage.sqlite |
| `src/safegate/core/__init__.py` | 5 | safegate.core.gate |
| `src/safegate/core/gate.py` | 69 | safegate.core.geometry, safegate.core.rules, safegate.core.voting |
| `src/safegate/core/geometry.py` | 95 | — |
| `src/safegate/core/ppe.py` | 66 | safegate.core.geometry |
| `src/safegate/core/rules.py` | 26 | — |
| `src/safegate/core/voting.py` | 37 | — |
| `src/safegate/pipeline/__init__.py` | 1 | — |
| `src/safegate/pipeline/common.py` | 45 | — |
| `src/safegate/pipeline/package.py` | 27 | safegate.pipeline.common |
| `src/safegate/pipeline/report.py` | 14 | safegate.pipeline.common |
| `src/safegate/pipeline/scan.py` | 40 | safegate.pipeline.common |
| `src/safegate/pipeline/split.py` | 54 | safegate.pipeline.common |
| `src/safegate/pipeline/validate.py` | 71 | safegate.pipeline.common |
| `src/safegate/storage/__init__.py` | 1 | — |
| `src/safegate/storage/evidence.py` | 47 | — |
| `src/safegate/storage/sqlite.py` | 83 | safegate.core.gate |
| `src/safegate/vision/__init__.py` | 1 | — |
| `src/safegate/vision/detector.py` | 99 | safegate.core.geometry, safegate.core.ppe |
| `src/safegate/vision/pipeline.py` | 124 | safegate.alerts, safegate.core.gate, safegate.core.geometry, safegate.core.ppe, safegate.storage.sqlite, safegate.vision.detector, safegate.vision.tracker |
| `src/safegate/vision/tracker.py` | 60 | safegate.core.geometry, safegate.vision.detector |
| `tests/integration/test_gate_golden.py` | 83 | safegate.core.geometry, safegate.core.ppe, safegate.storage.sqlite, safegate.vision, safegate.vision.detector |
| `tests/test_api_store.py` | 41 | safegate.api.app, safegate.storage.sqlite |
| `tests/test_auto_pipeline_config.py` | 114 | safegate.pipeline.validate |
| `tests/test_core.py` | 137 | safegate.core.gate, safegate.core.geometry, safegate.core.ppe, safegate.core.rules, safegate.core.voting |
| `tests/test_dataset_tools.py` | 44 | scripts.evaluate_events, scripts.prepare_dataset |
| `tests/test_demo_lifecycle.py` | 77 | safegate.core.geometry, safegate.vision, safegate.vision.detector, scripts |
| `tests/test_deployment_config.py` | 13 | — |
| `tests/test_pipeline.py` | 147 | safegate.pipeline.common, safegate.pipeline.package, safegate.pipeline.scan, safegate.pipeline.split, safegate.pipeline.validate |
| `tests/test_review_properties.py` | 60 | safegate.core.geometry, safegate.pipeline.split |
| `tests/test_storage.py` | 105 | safegate.alerts, safegate.core.gate, safegate.core.geometry, safegate.core.rules, safegate.storage.evidence, safegate.storage.sqlite, safegate.vision.detector |
| `tests/test_synthetic_tools.py` | 20 | scripts |
| `tests/test_tracker_detector.py` | 53 | safegate.core.geometry, safegate.core.ppe, safegate.vision.detector, safegate.vision.tracker |

## Luồng thực thi

- Demo dùng OpenCV để đọc video, detector để tạo hộp, centroid tracker để gắn ID, PPE inference để lấy trạng thái, gate/voter/rules để quyết định, alerts và SQLite để lưu sự kiện.
- CLI inbox gọi scan, validate, split, package tùy chế độ và report. Thư mục gold chỉ đi vào tập test khi tách dữ liệu.
- API và dashboard gọi EventStore. EvidenceStore là adapter độc lập. Camera reconnect, tracker ByteTrack/BoT-SORT và thực thi huấn luyện/evaluate/integrate tự động hiện là phần thiết kế.
