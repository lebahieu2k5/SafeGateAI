# SafeGate AI — DEVLOG

| Thời gian | Lệnh | Lỗi | Nguyên nhân | Cách sửa | Kết quả |
|---|---|---|---|---|---|
| 2026-12-05 | `pytest`, `ruff`, `mypy`, `bandit`, `pip-audit` và bộ đo CPU | BUG-032 đến BUG-034 | Trùng SHA giữa tập, vòng đời SQLite, hình học nhãn | Sửa theo từng commit và kiểm thử hồi quy | [Báo cáo phase/optimize](optimize/REPORT.md) |
| 2026-11-07 | `git rev-parse --is-inside-work-tree` | `fatal: not a git repository` | Repository chưa được khởi tạo | Khởi tạo Git trong `D:\hoc_sau`, tạo nhánh `phase/data-benchmark` | Đã chạy và kiểm chứng |
| 2026-11-07 | `python -m venv .venv` | Không có | Chưa có môi trường ảo | Tạo `.venv`, Python 3.11.5 | Đã chạy và kiểm chứng |
| 2026-11-07 | Tra cứu các URL `addyvip/SH17`, `ahmadmughees/Pictor-PPE` | HTTP 404 | URL giả định ban đầu không tồn tại | Không dùng URL; chuyển sang GitHub API/Kaggle chính thức | Đã kiểm chứng lỗi |
| 2026-11-07 | Tra cứu SH17 Kaggle API | Dataset khoảng 14.1 GB | Vượt ngưỡng tải 2 GB đã đặt | Không tải; chỉ lưu metadata và hướng dẫn Colab/Kaggle | Đã kiểm chứng |
| 2026-11-07 | `pytest --cov=safegate` | Coverage toàn package 55% | Pipeline/API/adapter chưa có test thiết bị thật | Không làm tròn số; bổ sung test tracker/detector và báo cáo coverage scoped business logic | Đang xử lý |
| 2026-11-07 | `ruff check`, `mypy` | Ruff 7 lỗi, mypy 3 lỗi | Style/import, mutable class attr, kiểu nullable | Sửa tối thiểu và chạy lại | Đã chạy xanh |
| 2026-11-07 | `pip-audit` | 23 cảnh báo trong pip/setuptools cũ | Venv tạo với tooling cũ | Nâng cấp pip/setuptools trong venv rồi audit lại | Đang xử lý |
| 2026-11-07 | Fixture `prepare_dataset.py` + `check_dataset.py` | Dataset một group thiếu val/test | Tool kiểm tra yêu cầu split đầy đủ | Luôn tạo ba thư mục split; không giả tạo ảnh/nhãn | Đã chạy xanh |
| 2026-11-07 | Fixture `evaluate_events.py` | `writer.writerow(locals())` gây thừa field và crash | Ghi toàn bộ local scope vào DictWriter | Ghi explicit metric dict và thêm regression test | Đã chạy xanh |
| 2026-11-07 | `pytest` regression sau sửa tool | Không có lỗi | — | Chạy lại toàn bộ test và compile | 17 passed, compile xanh |
| 2026-11-07 | `pip-audit` sau nâng cấp venv | Không còn vulnerability đã quét; package local bị skip vì không có trên PyPI | Đây là package project editable | Ghi chú skip, không che giấu output | Đã chạy kiểm chứng |
| 2026-11-07 | Ruff import-order regression | 1 lỗi I001 trong `test_dataset_tools.py` | Import script chưa alphabetic | Sắp xếp import, chạy lại toàn bộ kiểm tra | Đang xử lý |
| 2026-11-07 | `run_demo.py` smoke test trong `.venv` | `ModuleNotFoundError: cv2` | Global Python có thể có OpenCV nhưng `.venv` độc lập chưa có vision runtime | Thêm extra nhẹ `.[demo]`, không cài PyTorch/Ultralytics lớn | Đang xử lý |

## Quy tắc ghi log

- Mỗi lỗi chạy thật được ghi một dòng, kể cả lỗi do lệnh kiểm tra.
- Không ghi secret, token, ảnh riêng tư hoặc nội dung dataset vào Git.
- Số liệu benchmark phải trỏ tới file CSV/log thực tế; ô chưa có dữ liệu ghi `cần điền sau khi chạy thực nghiệm`.
| 2026-11-07 | Cài `.[demo]` và chạy smoke runtime | `.venv` thiếu cv2/numpy | Extra dev không bao gồm runtime video | Thêm extra demo nhẹ; cài thành công; không cài PyTorch lớn | Đã chạy xanh: 20 frames, 317.46 FPS NullDetector, DB health=True |
| 2026-11-07 | Chạy `run_demo.py` trước khi cài demo extra | `ModuleNotFoundError: cv2` | Venv sạch không có OpenCV | Cài `.[demo]` và chạy lại | Đã chạy xanh |
| 2026-11-07 | Mypy sau khi cài OpenCV | 2 lỗi type ở `VideoWriter_fourcc` và `imwrite` | Stub OpenCV không khớp dynamic API/frame object | Dùng type ignore có giải thích và `Any` cho frame boundary | Đã chạy xanh |
| 2026-11-07 | Smoke runtime sau tối ưu | Không có lỗi | — | Chạy `make_test_video` + `run_demo` trên 5 frame | 5 frames, exit 0 |
| 2026-11-07 | Tra cứu HF/Kaggle/Ultralytics model | Không tải/chạy model | Pha 1–2 chỉ khảo sát; license/class map nhiều model chưa đủ | Ghi metadata, license tag và trạng thái chờ chọn vào `docs/pretrained_survey.md` | Đã kiểm chứng metadata; chưa có baseline thực nghiệm |
| 2026-11-07 | Pha 1–2 survey verification | Không có lỗi mã nguồn | Tài liệu mới cần regression | Required files tồn tại; 17 passed; Ruff/Mypy/compile xanh; không tải dataset/model | Đã kiểm chứng |
| 2026-11-07 | Đối chiếu SH17 nguồn gốc | Không tải dữ liệu | Pha 1–3 chỉ khảo sát theo yêu cầu | Đọc Kaggle API, GitHub README/API, `sh17.yaml`, arXiv; ghi class/order/split/license và unknowns | Đã kiểm chứng tài liệu |
| 2026-11-07 | Mapping/gold-set design | Không có | Chưa được phép tạo script mapping hoặc tải dữ liệu | Tạo `docs/sh17_mapping_and_gold_set.md`, `docs/labeling_guide.md`; dừng trước code/download | Đã ghi thiết kế, chưa chạy dữ liệu thật |
| 2026-11-07 | Synthetic pipeline lần đầu | Output bị ghi vào thư mục derived dữ liệu thật | Auto pipeline chưa nhận diện inbox synthetic | Tách output theo `SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO` | Đã sửa và chạy lại xanh |
| 2026-11-07 | Synthetic A–D regression | Không có lỗi sau sửa | — | 120 ảnh giả, scan/validate/split/report | Exit 0; không dùng báo cáo thật |

| 2026-11-07 | Package Kaggle synthetic | Notebook JSON parse thành công; package template tạo thành công | Không có model/data thật để train | Tạo package có cảnh báo và notebook; không dùng synthetic metrics | Đã kiểm chứng package template |
| 2026-11-07 | Review vòng 0–2 | Nhiều lỗi logic được tái hiện | Finite line, retention symlink, SQLite thread, zip scan, config/class validation | Tạo regression tests và commit riêng | 8 bug sửa; 27 tests xanh |
| 2026-11-07 | Review static/security | Bandit cảnh báo random có seed; pip-audit local package skip | Random dùng cho reproducible split, không cryptography | Ghi lý do cục bộ; không tắt cảnh báo hàng loạt | Bandit 0 lỗi thực thi, audit không vulnerability |

## Tiếp quản ngày 2026-11-23

| Thời gian | Lệnh | Lỗi / thiếu | Nguyên nhân | Sửa hoặc đối sách | Kết quả |
|---|---|---|---|---|---|
| 2026-11-23 | `git status --short --branch`, `Get-FileHash`, `pip list` | Có dataset untracked và thiếu vision extras | Dataset cục bộ ngoài inbox, môi trường dành cho CPU | Ghi checksum inbox và package inventory. Giữ dataset cục bộ | `docs/review/environment.md` |
| 2026-11-23 | `pytest --cov-branch`, Ruff, mypy, compileall | mypy thiếu optional imports và stub. Baseline bỏ qua API và demo runtime | Extra chưa cài và coverage omit | Cài stub/API từ PyPI. Đo lại toàn `safegate` | `docs/review/baseline.md` và `docs/review/results.md` |
| 2026-11-23 | Regression tests theo từng BUG-009–023 và BUG-030–031 | Cổng, PPE, vòng đời track/camera, cleanup, split, readiness và Docker | Xem nguyên nhân theo ID | Viết test trước, sửa và chạy lại pytest/Ruff/mypy | `docs/BUGS.md` |
| 2026-11-23 | `pip_audit`, `bandit`, Vulture, Radon và `git grep` | Sandbox chặn PyPI audit. Quét Ruff rộng có cảnh báo quy ước | Proxy sandbox và rule rộng hơn Ruff mặc định | Chạy audit được cấp quyền. Ghi phân loại kiểm tra tĩnh | `docs/review/results.md` |
| 2026-11-23 | `pytest tests/integration`, `run_demo.py`, `auto_pipeline.py`, Starlette TestClient và Streamlit AppTest | Không có model đã xác minh, F/G chưa triển khai | Thiếu artifact huấn luyện và logic stage | Chạy smoke, test vàng và API/dashboard cục bộ | `docs/STATUS.md` |
| 2026-11-23 | Hypothesis và script mutation | Hai đột biến ban đầu sống sót | Thiếu test sát biên chia nhóm và cổng nhãn | Thêm ca kiểm tra đúng biên | `docs/review/mutation.md` |
| 2026-11-23 | `git add` và `git commit` sau `09583cf` | Yêu cầu ghi Git bị từ chối | Quyền ghi `.git` cần phê duyệt | Giữ thay đổi tiếp theo trong working tree | `docs/BLOCKERS.md` |
