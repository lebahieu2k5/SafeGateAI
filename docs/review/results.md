# Kiểm chứng SafeGate AI ngày 2026-11-23

Nhánh `phase/codex-review` được tạo từ `f21af9f`. Review ghi nhận 23 mục mới gồm 3 Critical, 19 High và 1 Medium. Đã sửa và chạy hồi quy cho 17 mục. Trong số đó, 9 mục đã commit và 8 mục nằm trong working tree sau khi quyền ghi Git bị từ chối. 6 mục High còn mở. [Sổ lỗi](../BUGS.md) · [Các hạng mục bị chặn](../BLOCKERS.md)

## Pytest và coverage

Chạy lần lượt bằng PowerShell từ thư mục dự án:

```powershell
$job = 'dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_verified'
foreach ($seed in 17,41,73) {
    .\.venv\Scripts\python.exe -m pytest -o addopts='' --basetemp "$job/pytest-$seed" --timeout=30 --randomly-seed=$seed --cov=safegate --cov-branch --cov-report=term-missing --cov-report="json:$job/coverage-$seed.json"
}
```

Mỗi seed pass 67 test. Log lưu trong `$job/pytest-<seed>.log`. Có một cảnh báo Starlette về HTTPX TestClient. Cảnh báo nằm ở adapter chạy test, các ca API đều chạy. JSON seed 73 cho tổng coverage gộp dòng/nhánh 93,4% và coverage riêng nhánh 149/168 (88,7%). Không áp ngưỡng nhánh cho module không có nhánh. Các module có nhánh đạt ngưỡng yêu cầu.

| Module trong `safegate` | Cover gộp | Số nhánh | Cover nhánh |
|---|---:|---:|---:|
| `__init__.py` | 100,0% | 0/0 | — |
| `alerts.py` | 81,6% | 5/6 | 83,3% |
| `api/__init__.py` | 100,0% | 0/0 | — |
| `api/app.py` | 87,1% | 2/2 | 100,0% |
| `core/__init__.py` | 100,0% | 0/0 | — |
| `core/gate.py` | 98,4% | 11/12 | 91,7% |
| `core/geometry.py` | 92,3% | 11/14 | 78,6% |
| `core/ppe.py` | 94,1% | 6/6 | 100,0% |
| `core/rules.py` | 100,0% | 4/4 | 100,0% |
| `core/voting.py` | 100,0% | 8/8 | 100,0% |
| `pipeline/__init__.py` | 100,0% | 0/0 | — |
| `pipeline/common.py` | 86,7% | 8/10 | 80,0% |
| `pipeline/package.py` | 100,0% | 2/2 | 100,0% |
| `pipeline/report.py` | 100,0% | 0/0 | — |
| `pipeline/scan.py` | 100,0% | 12/12 | 100,0% |
| `pipeline/split.py` | 100,0% | 12/12 | 100,0% |
| `pipeline/validate.py` | 91,9% | 15/16 | 93,8% |
| `storage/__init__.py` | 100,0% | 0/0 | — |
| `storage/evidence.py` | 89,1% | 8/10 | 80,0% |
| `storage/sqlite.py` | 95,2% | 3/4 | 75,0% |
| `vision/__init__.py` | 100,0% | 0/0 | — |
| `vision/detector.py` | 90,5% | 9/12 | 75,0% |
| `vision/pipeline.py` | 89,7% | 21/26 | 80,8% |
| `vision/tracker.py` | 100,0% | 12/12 | 100,0% |

## Công cụ tĩnh và dependency

Các lệnh Python dùng `.venv/Scripts/python.exe`.

| Lệnh | Kết quả |
|---|---|
| `-m ruff check src scripts tests dashboard.py notebooks/colab_train.py` | All checks passed. |
| `-m ruff check --select E,F,W,B,UP,S,SIM,C4,PL,RUF src scripts tests dashboard.py notebooks/colab_train.py --statistics` | 355 cảnh báo, chi tiết theo loại trong `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_verified/ruff-expanded.log`. S101 chỉ xuất hiện ở test. PLC0415 chủ yếu là import tùy chọn tại ranh giới adapter. E402 đánh dấu entry point điều chỉnh `sys.path`. S311 là chia ngẫu nhiên tái lập từ seed. E501, E702, W292, SIM108, C420 và các nhóm PLR/PLW còn là cấu trúc và quy ước mã. |
| `-m mypy --ignore-missing-imports src scripts` | 37 tệp pass. Lệnh không có `--ignore-missing-imports` báo thiếu Ultralytics trong venv. |
| `-m mypy --strict src/safegate/core` | 6 tệp pass. |
| `-m bandit -r src scripts dashboard.py notebooks/colab_train.py -f json -o dist/review-bandit-final.json` | 0 phát hiện. Có 2 chỗ B311 được bỏ qua theo comment về split tái lập. |
| `-m pip_audit --timeout 5 --cache-dir dist/review-audit-cache --progress-spinner off --local --skip-editable -f json -o dist/review-pip-audit.json` | 109 gói được ghi nhận, 0 advisory tìm thấy. Project editable bị loại khỏi truy vấn PyPI. |
| `-m compileall -q src scripts tests dashboard.py notebooks/colab_train.py` | Exit 0. |
| `-m vulture src scripts dashboard.py --min-confidence 80` | Không có mục báo ở ngưỡng đã chạy. |
| `-m radon cc src scripts dashboard.py -s -n C` | Log `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_verified/radon.log`. `validate_manifest` và `auto_pipeline.main` ở mức D. Các hàm còn lại trong log ở mức C. |

Quét `git grep -I -l -E` trên mã theo dõi và từng revision từ `git rev-list --all`, thêm `rg -l` trên log workspace. Mẫu thường gặp gồm khóa PEM, GitHub, AWS, Slack và khóa API theo tiền tố. Kết quả in số đường dẫn khớp, cả ba phạm vi đều bằng 0. Phạm vi regex giới hạn ở các định dạng đó.

## Tích hợp và toàn vẹn dữ liệu

- Chạy Uvicorn qua `scripts/run_api.py` và Streamlit trên loopback. `health/live`, `health/ready`, `events` và endpoint sức khỏe dashboard trả 200. `events?limit=0` trả 422. TestClient cũng xác nhận readiness trả 503 khi store không khỏe. AppTest chạy trang dashboard. Nguồn `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_services/result.txt` và `tests/test_api_store.py`.
- Chạy `docker compose --env-file dist/review-compose-empty.env config --format json`. Cổng công bố là `127.0.0.1:8000`. Test cấu hình kiểm tra cả Dockerfile và `.dockerignore`.
- Chạy `scripts/check_dataset.py --data data/ppe` được `DATASET OK` cho cấu trúc mặc định. `scripts/auto_pipeline.py --mode auto --dry-run` trả 0 trên inbox dự án.
- Chạy `Get-ChildItem data/inbox -File -Recurse | Get-FileHash` trước và sau. Inbox chỉ có `inbox_config.yaml` với SHA-256 `47930EA6C6D0A2D20267C5FDB0AA05796ADEFFB2E85F4EA87C46184BA27228F1` ở cả hai lần. `data/raw_videos/` vẫn ở vị trí ban đầu và untracked.
- Kết quả demo video, chuẩn bị dataset, kiểm thử vàng và soak có thể tái lập bằng hướng dẫn riêng. [Kiểm thử synthetic](SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/README.md)

Tiêu chí hoàn tất toàn bộ chưa đạt. Bộ test hiện tại pass và đạt ngưỡng nhánh. Bộ vàng chưa có các ca snapshot, ID switch và reconnect. Chưa có hai lượt liên tiếp không phát hiện High/Critical. Các lỗ hổng thiết kế, xác thực và dữ liệu thật nằm trong [BLOCKERS.md](../BLOCKERS.md).
