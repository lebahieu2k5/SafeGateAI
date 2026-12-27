# Kiểm thử dữ liệu giả

**SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO.** Kết quả chỉ phản ánh hành vi của mã trên fixture.

## Pipeline và video

```powershell
$root = 'dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_verified_smoke'
.\.venv\Scripts\python.exe scripts/make_synthetic_dataset.py --output "$root/fixture" --images 120
.\.venv\Scripts\python.exe scripts/auto_pipeline.py --mode auto --inbox "$root/fixture/inbox"
.\.venv\Scripts\python.exe scripts/auto_pipeline.py --mode auto --inbox "$root/fixture/inbox" --force
.\.venv\Scripts\python.exe scripts/make_test_video.py --output "$root/smoke.mp4" --frames 40
.\.venv\Scripts\python.exe scripts/run_demo.py --source "$root/smoke.mp4" --db "$root/events.db" --no-display --no-sound --max-frames 40
```

Lần đầu dừng ở B với mã 2 vì số mẫu chưa đạt cổng chất lượng. Lần dùng `--force` trả 0, chạy A/B/D/E (tạo package)/H, tách 80 train, 20 val và 20 test. C chưa triển khai, F/G được ghi là blocked. Nguồn `$root/derived/pipeline_state.json`, `$root/reports/RUN_REPORT_latest.md` và `$root/kaggle_package/package_manifest.json`. Demo đọc hết 40 frame với NullDetector, theo `$root/demo.log`.

## Soak Windows

```powershell
$work = 'dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_review'
.\.venv\Scripts\python.exe scripts/make_test_video.py --output "$work/smoke.mp4" --frames 40
.\.venv\Scripts\python.exe docs/review/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/soak_windows.py --work $work --csv "$work/repeat.csv"
```

Lần cuối dùng CSV trong thư mục này. Vòng đọc video tạo lại OpenCV capture và mở/đóng SQLite mỗi lượt, với hộp người/head giả định và âm thanh tắt. Script đo working set, private bytes và số handle ngay trong cùng tiến trình bằng Windows API. Thời lượng 180 giây, 37 mẫu, 5.575 lượt. Từ giây 30 đến hết, working set dao động 63.393.792–64.794.624 byte, private bytes 304.869.376–305.852.416 byte và handle giữ ở 279. Working set tăng khi làm nóng rồi dao động trong khoảng này. Không quan sát thấy tăng đều trong cửa sổ đo. [CSV của lần cuối](SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_soak_2026-11-23_final.csv)

## Kiểm thử vàng

`python -m pytest tests/integration --timeout=30 --basetemp dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_pytest` chạy 9 ca pass. Ca đủ PPE, thiếu một hoặc hai món, che khuất, hai người, dao động, vào rồi ra và ra rồi vào đều xác nhận event và alert SQLite. Kiểm tra hình ảnh riêng của `EvidenceStore` đọc lại được JPEG và báo lỗi khi không ghi được. Snapshot gắn với lượt, chuyển ID và camera reconnect chưa được kiểm chứng trong bộ vàng. [Test vàng](../../../tests/integration/test_gate_golden.py)
