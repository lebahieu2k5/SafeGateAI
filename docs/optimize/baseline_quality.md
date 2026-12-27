# Nền chất lượng

Đo trên Windows bằng Python 3.11.5 trong `.venv`, từ mã `da1159b`.

| Lệnh | Kết quả | Nguồn |
|---|---|---|
| `python -m pytest --timeout=30 --cov=safegate --cov-branch --randomly-seed=41` | 122 test đạt, coverage kết hợp 88%, một cảnh báo deprecation của TestClient | `dist/opt-baseline.txt` |
| `python -m ruff check --select E,F,W,B,UP,S,SIM,C4,PL,RUF src scripts tests dashboard.py notebooks/colab_train.py` | 843 mục với luật mở rộng | `dist/opt-ruff.txt` |
| `python -m mypy --ignore-missing-imports --check-untyped-defs src scripts` | 50 tệp, không có lỗi | `dist/opt-mypy-stricter.txt` |
| `python -m bandit -r src scripts dashboard.py notebooks/colab_train.py` | Không có phát hiện trong phạm vi quét, có cảnh báo về chỉ thị comment | `dist/opt-bandit.txt` |
| `python -m compileall -q src scripts tests` | Mã thoát 0 | Kiểm tra cú pháp Python trong ứng dụng và test |
| `python -m vulture src scripts --min-confidence 80` và `python -m radon cc -s -n C src scripts` | Vulture không báo ở ngưỡng đã chọn. Radon ghi các hàm phức tạp phục vụ rà soát | `dist/opt-vulture.txt`, `dist/opt-radon.txt` |
| `python -m pip_audit --timeout 5 --progress-spinner off -f json -o dist/opt-audit.json` | 13 mục trên Torch và ONNX, 11 mã duy nhất | `dist/opt-audit.json` |

Các phát hiện Ruff mở rộng gồm định dạng, typing, quy tắc thiết kế và các điểm cần rà soát thủ công. Đường cú pháp `subprocess` trong công cụ đo dùng danh sách đối số, tệp cục bộ và thời hạn. Phạm vi mặc định vẫn dùng cấu hình Ruff của dự án. Chi tiết còn mở ở [BLOCKERS](../BLOCKERS.md).
