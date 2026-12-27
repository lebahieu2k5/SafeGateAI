# SafeGate AI — trạng thái

## Nhánh phase/optimize ngày 2026-12-05

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Kiểm thử hồi quy, API qua TestClient, dashboard qua AppTest, demo OpenCV và hai CLI dry-run | Đã chạy cục bộ | [Báo cáo](optimize/REPORT.md) |
| Suy luận CPU từ video cục bộ với checkpoint hiện hành | Đã đo thời gian đọc và nhận diện | [Nền hiệu năng](optimize/baseline_perf.csv) |
| Inbox | Đã đối chiếu SHA-256 trước và sau | `dist/opt-inbox-before.csv` |
| Camera thật, Docker build, Kaggle/Colab GPU, độ chính xác gold và cảnh báo thật | Chưa nghiệm thu trong vòng này | [Giới hạn](BLOCKERS.md) |

## Kết quả từ các vòng trước

Các dòng dưới đây ghi kết quả lịch sử. Chỉ các hạng mục ở bảng trên được xác nhận lại trong vòng này.

| Hạng mục | Trạng thái | Lệnh | Bằng chứng |
|---|---|---|---|
| Môi trường và nhánh | Đã chạy và kiểm chứng | `python --version`, `git status --short --branch`, `python -m pip list` | [Môi trường](review/environment.md) |
| Logic cổng và hồi quy | Đã chạy và kiểm chứng | `pytest --cov-branch --randomly-seed=<seed>` | [Kết quả review](review/results.md) · [Sổ lỗi](BUGS.md) |
| Chuẩn bị inbox và tạo package | Đã chạy và kiểm chứng | `scripts/auto_pipeline.py --mode auto` trên fixture, thử cổng chất lượng và chạy lại với `--force` | [Kiểm thử synthetic](review/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/README.md) |
| Demo OpenCV, API và dashboard | Đã chạy và kiểm chứng | `scripts/run_demo.py`, `scripts/run_api.py`, `streamlit run dashboard.py`, TestClient và AppTest | [Kết quả review](review/results.md) |
| Soak và test vàng mô phỏng | Đã chạy và kiểm chứng | `soak_windows.py`, `pytest tests/integration` | [Phạm vi synthetic](review/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/README.md). Snapshot và reconnect còn thiếu. |
| Kiểm tra tĩnh | Đã chạy và kiểm chứng | Ruff, mypy, Bandit, pip-audit, Vulture, Radon, compileall | [Kết quả và cảnh báo](review/results.md) |
| Pipeline thực thi toàn A–H, auth, face blur | Bị chặn | — | [Các hạng mục bị chặn](BLOCKERS.md) |
| Đóng gói Kaggle, CLI giả lập và nhập kết quả | Đã chạy và kiểm chứng | `scripts/kaggle_train.py --dry-run`, `pytest tests/test_kaggle_workflow.py` | Kernel private, kiểm tra trạng thái, giới hạn tải, SHA-256, schema, idempotence và resume mô phỏng. [Hướng dẫn Kaggle](KAGGLE_TRAINING.md) |
| Smoke YOLO11n, ONNX và đánh giá CPU với fixture | Đã chạy và kiểm chứng | `scripts/kaggle_smoke.py` và `verify_cpu.py` trong thư mục fixture | `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_kaggle_release/`, gồm manifest, log, checksum và báo cáo CPU. |
| Kiểm thử nhánh Kaggle ngày 2026-11-23 | Đã chạy và kiểm chứng | `pytest --cov=safegate --cov-branch --randomly-seed=41` | 85 test pass. Coverage nhánh `safegate` 224/274 (81,75%). Log và JSON nằm trong `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_kaggle_verification/`. |
| Kaggle GPU, resume và gold thật | Bị chặn | `kaggle --version`, kiểm tra tồn tại credential và nội dung thư mục gold | CLI 2.2.5 sẵn sàng. Thiếu owner, thông tin đăng nhập và ảnh gold. Chưa gửi kernel. [Các hạng mục bị chặn](BLOCKERS.md) |
| Nhánh Kaggle và inbox | Đã chạy và kiểm chứng trong vòng Kaggle | `git status --short --branch`, `Get-FileHash` | `phase/kaggle-train` được tách sau khi lưu review cũ ở `7981b5d`. Checksum inbox giữ nguyên. |
