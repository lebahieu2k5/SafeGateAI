# SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO THỰC NGHIỆM

Các bảng `baseline.csv` và `after.csv` đo riêng tracker, gate/voter, rules, JPEG bằng chứng, SQLite, API tại máy, dashboard và các bước chuẩn bị dữ liệu khả dụng. Mỗi chỉ số có năm mẫu. Fixture dùng khung nhân tạo cùng một hộp người và bộ dữ liệu giả tạo bằng `scripts/make_synthetic_dataset.py`. Kết quả AppTest đo thời gian chạy lại dashboard. API đo request nội bộ qua TestClient.

Chạy `python docs/optimize/benchmark_synthetic.py baseline` với `PYTHONPATH` trỏ vào mã nền, sau đó chạy `python docs/optimize/benchmark_synthetic.py after` với mã hiện tại. Dùng bản trích mã ở mục chạy lại trong [báo cáo kỹ thuật](../REPORT.md). Kết quả thủ công lưu ở `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_opt_benchmark/`.

[Hồ sơ voter](../profile_voting.md) dùng một kịch bản riêng và kiểm tra toàn bộ đầu ra trước khi đo.

## Tái lập soak test

Trỏ `PYTHONPATH` vào mã nền cho lượt `baseline` và vào `src` cho lượt `after`. Dùng một thư mục riêng cho mỗi lượt. Dưới đây là lệnh cho lượt `after`.

```powershell
$work = 'dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_soak_repeat_after'
./.venv/Scripts/python.exe scripts/make_test_video.py --output "$work/smoke.mp4" --frames 40
./.venv/Scripts/python.exe docs/review/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/soak_windows.py --work $work --csv "$work/after.csv" --seconds 900
```

Script lặp demo với stub detector và lấy mẫu tài nguyên tiến trình mỗi 5 giây. CSV lưu working set, private bytes và số handle. Đây là bài đo dài một lượt trên mỗi phiên bản, trong khi các benchmark ngắn dùng năm lượt.

Mỗi bản đã chạy đủ 900 giây. Số handle giữ ở 288 trong toàn bộ mẫu ở cả hai bản. Working set lớn nhất lần lượt là 66,04 MiB và 66,02 MiB. Các cửa sổ sau phút thứ năm dao động, chưa quan sát thấy xu hướng tăng liên tục. Bản trước chạy 16.328 vòng và bản sau chạy 17.960 vòng. Hai lượt chịu tải nền khác nhau nên số vòng chỉ dùng để xác nhận phép thử đã chạy.

[Mẫu trước](../SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_soak_2026-12-05_baseline.csv) · [Mẫu sau](../SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_soak_2026-12-05_after.csv)
