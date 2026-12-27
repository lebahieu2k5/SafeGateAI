# SafeGate AI — rà soát và đo trên phase/optimize

So với `da1159b`, vòng này sửa hai lỗi High và một lỗi Medium. Pipeline chặn ảnh giống hệt giữa train và validation, từ chối nhãn YOLO suy biến, quá nhỏ hoặc vượt cạnh ảnh. API mở và đóng SQLite theo vòng đời ứng dụng. [Tái hiện, test và commit](../BUGS.md)

Cơ chế bỏ phiếu giữ nguyên kết quả trên bộ test đặc trưng và toàn bộ chuỗi đầu vào mô phỏng đã so sánh. Phần quét PPE vẫn dùng cùng checkpoint, kích thước và ngưỡng. [Hồ sơ đo voter trên dữ liệu giả](profile_voting.md)

## Hiệu năng video

Đo video cục bộ ở đường nhận diện web với checkpoint hiện hành, CPU, tiến trình mới cho mỗi lần đo, một khung khởi động và tám khung được đo. Các lần chạy còn có tác vụ kiểm thử cục bộ. Phép đo không gồm giao diện trình duyệt, lưu video hay hiển thị camera. [Nền hiệu năng](baseline_perf.csv) · [So sánh](results.csv)

| Chỉ số, 5 lượt mỗi bản | Trước, trung bình ± SD | Sau, trung bình ± SD |
|---|---:|---:|
| Nạp model, ms | 19506,56 ± 2802,08 | 14281,93 ± 1220,91 |
| Đọc video, ms/khung | 1,19 ± 0,30 | 1,19 ± 0,42 |
| Toàn khối nhận diện, ms/khung | 692,84 ± 438,38 | 366,69 ± 60,88 |
| Tiền xử lý trong predictor, ms/khung | 8,04 ± 3,88 | 5,95 ± 1,78 |
| Suy luận trong predictor, ms/khung | 675,69 ± 430,15 | 354,70 ± 60,87 |
| Hậu xử lý trong predictor, ms/khung | 6,76 ± 4,08 | 4,13 ± 0,69 |
| Đọc và nhận diện, FPS | 1,79 ± 0,73 | 2,78 ± 0,48 |
| RSS lớn nhất trong các mẫu, MiB | 399,47 ± 1,13 | 400,08 ± 0,98 |

Cùng SHA-256 đầu ra nhận diện ở tất cả 10 lần chạy. Hash và 5 mẫu gốc mỗi bản có trong `dist/optimize/{baseline,after}-raw.json`. Các giá trị tiền xử lý, suy luận và hậu xử lý cộng thời gian các lần gọi model PPE và pose trong mỗi khung. Chênh lệch độ trễ toàn khối nhỏ hơn độ lệch của nền và tải CPU không được cố định. Chưa có bằng chứng tăng tốc nhận diện PPE ở đường web.

Tối ưu được giữ nằm trong voter của demo cổng. Không có thay đổi sản phẩm nào cần hoàn tác. Chưa bật ONNX mới, INT8, FP16, giảm kích thước hoặc bỏ khung. Để chọn các thay đổi đó cần so độ chính xác trên tập gold độc lập và tốc độ trên cùng phần cứng.

## Kiểm tra chất lượng

- Ba seed 17, 41 và 73 đều đạt với 142 test mỗi lần. Bốn test JavaScript đạt khi chạy `node --test tests/media_motion.test.cjs tests/folder_zip.test.cjs`. Nhật ký Python nằm trong `dist/optimize/pytest-{17,41,73}.txt`. [Nền chất lượng](baseline_quality.md)
- CLI demo, API loopback và TestClient, dashboard qua AppTest và export ảnh/video chạy với fixture. `docker compose config --quiet` xác minh cấu hình tĩnh. Đường dữ liệu thử A/B/D/E/H. Chưa chạy đủ A–H vì C/F/G chưa khả dụng. [Kết quả đo mô phỏng](SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/README.md)
- Soak test mô phỏng trước và sau đều hoàn tất 15 phút, chưa quan sát thấy RAM hoặc handle tăng liên tục. Camera thật và đường chạy có model vẫn cần nghiệm thu dài. [Nhật ký tài nguyên mô phỏng](SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO/README.md)
- Ruff theo cấu hình dự án, mypy và compileall đạt. Bandit không báo vấn đề ở phạm vi ứng dụng. Cảnh báo công cụ và phần phụ thuộc cần kiểm tra bản vá ghi trong [BLOCKERS](../BLOCKERS.md).
- Ba lượt đã ghi phạm vi, trong đó hai lượt cuối tập trung vào đường gọi và các trường hợp biên. Chưa đủ hai lượt rà soát toàn bộ liên tiếp đạt tiêu chí Critical/High. [Phạm vi rà soát](../REVIEW_COVERAGE.md)

Coverage nhánh là **403/506 (79,64%)** ở cả ba seed. Không có module có nhánh nào dưới 70%. Năm module lõi và pipeline đạt mục tiêu riêng 85%.

| Module | Nhánh đã kiểm tra |
|---|---:|
| Gate | 11/12 |
| Voting | 13/14 |
| Rules | 4/4 |
| Split | 16/16 |
| Validate | 15/16 |

Checkpoint, video cục bộ và inbox được giữ tại máy. Để xác nhận mAP và tỷ lệ báo sai cần tập gold độc lập có nhãn và video camera thật có đáp án.

## Chạy lại phép đo CPU

```powershell
New-Item -ItemType Directory -Force dist/optimize | Out-Null
git archive -o dist/optimize/baseline-src.zip da1159b src
Expand-Archive dist/optimize/baseline-src.zip dist/optimize/baseline-checkout -Force
$env:PYTHONPATH = (Resolve-Path dist/optimize/baseline-checkout/src).Path
./.venv/Scripts/python.exe docs/optimize/benchmark.py baseline
$env:PYTHONPATH = (Resolve-Path src).Path
./.venv/Scripts/python.exe docs/optimize/benchmark.py after
```

Video dùng trong lần đo là `data/raw_videos/videooo/videoplayback.mp4`. Checkpoint PPE và pose được xác minh với các hồ sơ `configs/media_web_model.json` và `configs/ppe_pose_model.json`.
