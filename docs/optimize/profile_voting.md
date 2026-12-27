# Hồ sơ temporal voting

**SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO THỰC NGHIỆM**

Trong cProfile của 30.000 cập nhật, `TemporalVoter.current` trước thay đổi có 2,397 giây tích lũy trên tổng 2,784 giây của kịch bản. Vùng đếm duyệt lại quan sát hợp lệ và cấp phát danh sách lọc. Thay bằng hai phép đếm trên cửa sổ hiện hữu giữ nguyên số quan sát, thứ tự ưu tiên và xử lý `unknown`.

Chạy năm cặp xen kẽ trên cùng tiến trình, đối chiếu toàn bộ 30.000 kết quả trước khi đo. Trung bình ± độ lệch chuẩn mẫu là **788,27 ± 68,52 ms** trước và **483,44 ± 30,95 ms** sau. Thời gian của kịch bản giảm **38,7%**. Phạm vi chỉ gồm voter và chi phí gọi trong bài đo.

```powershell
./.venv/Scripts/python.exe docs/optimize/benchmark_voting.py dist/optimize/baseline-checkout/src/safegate/core/voting.py
```

Các mẫu và hồ sơ cProfile nằm trong `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_opt_benchmark/`. Commit `344b414` chứa thay đổi và test đặc trưng.
