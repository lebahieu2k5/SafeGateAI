# SafeGate AI

**SafeGate AI** là dự án nhận diện trang bị bảo hộ lao động (PPE) để hỗ trợ giám sát tại cổng kiểm soát. Hệ thống chạy cục bộ trên CPU. Web dùng **YOLO26n** để nhận diện bốn lớp `helmet`, `no_helmet`, `vest` và `no_vest`, rồi kết hợp **YOLO26n Pose** để gắn kết quả mũ và áo với từng người.

## Kết quả đã làm được

- **Kiểm tra PPE trên web** từ ảnh, video hoặc camera trực tiếp. Người dùng có thể chọn nguồn camera, phóng to vùng cần kiểm tra và xem cảnh báo trên vị trí tương ứng.
- **Xử lý và tải kết quả** cho từng tệp hoặc cả thư mục. Web hỗ trợ so sánh trước–sau, xuất ảnh PNG, video WebM và tải hàng loạt qua ZIP.
- **Demo giám sát qua cổng** theo dõi người qua nhiều khung hình, phát hiện lượt qua vạch ảo, phát cảnh báo và ghi sự kiện vào SQLite khi bật lưu trữ.
- **Đánh giá mô hình** trên **619 ảnh test** của bộ dữ liệu hiện có, đạt **86,60% mAP50** và **51,00% mAP50–95**. Đây là điểm phát hiện hộp PPE. Tỷ lệ cảnh báo đúng tại cổng còn cần đo trên bộ dữ liệu độc lập. [Báo cáo đánh giá](docs/review/PPE_REVIEW_2026-12-10.md)

## Chạy thử trên Windows

Dùng Git và Python 3.11 trong PowerShell. Các lệnh bên dưới chạy từ thư mục chứa `pyproject.toml` sau khi tải kho.

```powershell
git clone https://github.com/lebahieu2k5/SafeGateAI.git
cd SafeGateAI
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[media-web,dashboard]"
.\.venv\Scripts\python.exe scripts/run_media_web.py --no-model
```

Mở [web SafeGate AI](http://127.0.0.1:8765) để kiểm tra giao diện và xem ảnh hoặc video. Nhấn **Ctrl+C** trong cửa sổ PowerShell để dừng máy chủ.

> **Muốn nhận diện PPE?** Bản tải từ GitHub chỉ có mã nguồn, cấu hình và tài liệu. Chế độ `--no-model` chỉ xem trước. Để phát hiện trang bị và cảnh báo theo từng người, cần chuẩn bị hai tệp đầu tiên trong bảng sau.

## Chuẩn bị mô hình

| Thành phần | Đường dẫn tính từ thư mục dự án | Hồ sơ kiểm tra |
|---|---|---|
| YOLO26n PPE bốn lớp | `data/kaggle_results/ppe_train_yolo26n/best.onnx` | [PPE](configs/media_web_model.json) |
| YOLO26n Pose | `models/yolo26n-pose.pt` | [Pose](configs/ppe_pose_model.json) |
| Găng tay và ủng, thử nghiệm | `dist/gloves_boots_20261216/cpu_acceptance_20261217/candidate.onnx` | [Găng tay và ủng](configs/limb_ppe_model.json) |

Sao chép bản xuất PPE đã xác minh từ máy huấn luyện vào đúng đường dẫn. Web đối chiếu kích thước và SHA-256 với hồ sơ đã chọn. Nếu dùng một lần huấn luyện khác, hãy kiểm tra nguồn, thứ tự lớp và kết quả đánh giá theo [quy trình Kaggle](docs/KAGGLE_TRAINING.md) trước khi thay hồ sơ. Tên `best.onnx` riêng lẻ chưa đủ để xác định mô hình.

Nếu chưa có trọng số Pose, tải từ Ultralytics bằng lệnh sau.

```powershell
New-Item -ItemType Directory models -Force | Out-Null
curl.exe -fL --max-time 60 --max-filesize 7878574 -o models/yolo26n-pose.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-pose.pt
```

Dừng phiên xem trước rồi chạy lệnh sau để mở web có nhận diện.

```powershell
.\.venv\Scripts\python.exe scripts/run_media_web.py --port 8765
```

Chọn tệp hoặc bật camera, sau đó bấm **Bắt đầu nhận diện**. Chỉ thêm `--limb-ppe` khi có đủ cả ba mô hình. Xem [giới hạn đánh giá găng tay và ủng](docs/GLOVES_BOOTS_TRAINING.md).

## Cấu hình giám sát và Dashboard

Mở cửa sổ PowerShell thứ hai tại thư mục dự án.

```powershell
.\.venv\Scripts\streamlit.exe run dashboard.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Truy cập [Dashboard](http://127.0.0.1:8501) và mở **Cấu hình giám sát web**. Các giá trị mặc định nằm trong [monitoring.yaml](configs/monitoring.yaml).

| Tham số | Mặc định | Chức năng |
|---|---|---|
| `positive_confidence` | 35% | Xét bằng chứng có mũ hoặc áo khi ghép với người |
| `negative_confidence` | 50% | Xét bằng chứng thiếu mũ hoặc áo |
| `limb_confidence` | 35% | Xét găng tay và ủng khi bật mô hình bổ sung |
| `monitored` | Mũ, áo, găng tay, ủng | Chọn các nhãn được phép hiển thị |
| `roi` | `[0, 0, 1, 1]` | Lọc kết quả trong hình chữ nhật trên toàn khung |

Bấm **Lưu cấu hình** rồi tải lại trang nhận diện để cập nhật ngưỡng, nhãn và vùng giám sát. Khi dùng ROI một phần khung hình, viền xanh trên camera đánh dấu vùng giám sát. Có thể kiểm tra tại [cấu hình đang áp dụng](http://127.0.0.1:8765/api/monitoring). Ví dụ `[0.25, 0, 0.75, 1]` giữ nửa giữa khung hình theo chiều ngang. Hệ thống xét tâm cạnh dưới hộp người và tâm hộp trang bị. Mô hình vẫn xử lý toàn bộ ảnh đầu vào. [Chi tiết ngưỡng và ROI](docs/MONITORING_CONFIG.md)

Dashboard đọc lịch sử của **demo qua cổng** trong SQLite. Khi chưa có dữ liệu sự kiện, bạn vẫn có thể chỉnh cấu hình. Web 8765 xử lý ảnh và video độc lập với lịch sử này.

## Luồng xử lý

```mermaid
flowchart LR
    A["Ảnh, video hoặc camera"] --> B["YOLO26n PPE"]
    A --> C["YOLO26n Pose"]
    B --> D["Ghép mũ và áo với từng người"]
    C --> D
    D -->|Ảnh| E["Kết quả trên web"]
    D -->|Video và camera| F["Theo dõi và tổng hợp nhiều khung"]
    F --> E
    G["Demo qua cổng"] --> H["Theo dõi, vạch ảo và quy tắc"]
    H --> I["Sự kiện SQLite"]
    I --> J["Dashboard và API"]
```

## Sử dụng ảnh, video và camera

Tệp xem trước ở trong trình duyệt, khung nhận diện xử lý trong RAM trên máy cục bộ. Giới hạn tệp 150 MiB. Trình duyệt cần hỗ trợ codec của tệp video. Web hiển thị hộp PPE theo khung, chức năng sự kiện qua cổng nằm ở lệnh demo riêng.

Với một tệp video, bấm **Tải video đã xử lý** để quét toàn bộ tệp với ngưỡng đang chọn. Trình duyệt tự tải WebM có hộp và cảnh báo PPE khi xử lý xong. Tệp WebM không kèm âm thanh.

Khi nhận diện, khung đỏ **Thiếu mũ** nằm ở đầu, **Thiếu áo** nằm ở vùng áo. Khi thiếu cả hai và cả hai lớp đang hiển thị, khung đỏ bao quanh người. Ảnh tĩnh được đánh giá theo một khung. Video và camera cần ít nhất 5 khung khác nhau có quan sát hợp lệ trước khi hiện cảnh báo. Tua sẽ bắt đầu tích lũy lại ở đoạn mới.

Bấm **Bật camera** và cho phép trình duyệt dùng camera để quét trực tiếp. Bấm **Tắt camera** hoặc chọn tệp khác để ngắt camera. Web chỉ xin quyền hình ảnh và xử lý khung hình trong bộ nhớ trên máy.

Menu **Nguồn camera** cho phép chọn webcam laptop, webcam USB hoặc điện thoại mà Windows đã nhận là webcam. Nếu lúc đầu menu chỉ có **Camera mặc định**, hãy bật camera và cấp quyền để trình duyệt hiện danh sách thiết bị. Có thể chuyển nguồn ngay trong lúc quét.

- Android có chế độ USB **Webcam**: cắm cáp hỗ trợ truyền dữ liệu, mở thông báo USB trên điện thoại và chọn **Webcam**. [Hướng dẫn cho Google Pixel](https://support.google.com/pixelcamera/answer/14274129)
- Trên Windows 11, có thể liên kết Android qua **Settings → Bluetooth & devices → Mobile devices**, rồi bật **Use as connected camera**. [Hướng dẫn Microsoft](https://support.microsoft.com/en-us/windows/apps/phonelink/use-your-mobile-device-s-camera)

Để xử lý nhiều ảnh hoặc video, dùng **Chọn thư mục** rồi **Xử lý thư mục**. Mỗi dòng cho xem kết quả trước/sau, thời gian xử lý và tải tệp. **Tải tất cả (.zip)** đóng gói PNG và WebM đã xử lý thành công. Phần thư mục có chế độ quét và ngưỡng riêng.

Trong **So sánh**, dùng **+** để phóng to trực tiếp ở cột **Ảnh gốc**, kéo vùng xem rồi bấm **Quét vùng đang xem**. Kết quả vùng xuất hiện ở cột **Sau nhận diện**. Với video, tua **Video gốc** đến thời điểm cần xem. Nút quét tự tạm dừng video và kiểm tra khung hình tại thời điểm đó. **Vừa khung** trở về chế độ xem toàn tệp và các liên kết tải vẫn dùng kết quả đã xuất khi xử lý thư mục.

## So sánh ảnh YOLO26n và YOLO26m

Trang thử ở cổng 8767 dùng trọng số Detect COCO chính thức. Từ thư mục dự án, tải hai trọng số vào thư mục models rồi chạy trang.

```powershell
New-Item -ItemType Directory -Path models -Force | Out-Null
curl.exe -fL --max-time 180 --max-filesize 5544453 -o models/yolo26n.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.pt
curl.exe -fL --max-time 180 --max-filesize 44255705 -o models/yolo26m.pt https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt
.\.venv\Scripts\python.exe scripts/run_yolo26_compare.py
```

Mở [trang so sánh ảnh](http://127.0.0.1:8767), chọn mô hình, chọn ảnh rồi bấm **Chạy nhận diện** và **Tải ảnh PNG**. Trang kiểm SHA-256 của trọng số trước khi nạp. Hai mô hình COCO hỗ trợ phát hiện người và đồ vật phổ thông. Đánh giá mũ và áo bảo hộ cần trọng số huấn luyện riêng cho các nhãn PPE.

## Dữ liệu và quyền riêng tư

Kho công khai loại trừ ảnh, video, nhãn huấn luyện, tệp mô hình, bản ghi âm, SQLite, thông tin đăng nhập và báo cáo cá nhân. Chỉ dùng dữ liệu có quyền sử dụng. Giữ máy chủ và lịch sử sự kiện trên máy cục bộ.

- **Âm thanh**. Đặt các bản ghi được phép dùng vào [thư mục audio](web/media/audio/README.md). Khi thiếu tệp, khả năng phát giọng dự phòng phụ thuộc trình duyệt.
- **Telegram**. Tính năng gửi ảnh tắt mặc định. Đọc [hướng dẫn đồng ý và thiết lập](docs/TELEGRAM_ALERTS.md) trước khi bật. Không ghi mã truy cập vào mã nguồn.
- **Kaggle**. Điền tài khoản của bạn vào `owner` trong [kaggle.yaml](configs/kaggle.yaml) khi cần huấn luyện. Các ví dụ `example-owner` thay cho tài khoản riêng. Ba nguồn dữ liệu riêng trong [cloud_artifacts.py](src/safegate/pipeline/cloud_artifacts.py) là tên mẫu. Chỉ dùng tùy chọn phụ thuộc các nguồn này khi đã xác minh lại bộ dữ liệu và quyền truy cập. [Dữ liệu SH17 và tập gold](docs/sh17_mapping_and_gold_set.md)

## Kiểm thử

Cài thêm các gói phát triển. Chạy từ bản sao Git có lịch sử commit để các bài kiểm tra kế hoạch Kaggle đọc được mã phiên bản.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
New-Item -ItemType Directory -Force dist | Out-Null
.\.venv\Scripts\python.exe -m pytest --timeout=30 --basetemp dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_pytest
```

Kiểm thử giao diện với Node.js có hỗ trợ `node --test`.

```powershell
$tests = Get-ChildItem tests\*.test.cjs | ForEach-Object { $_.FullName }
node --test $tests
```

## Cấu trúc dự án

| Thư mục | Nội dung |
|---|---|
| [src/safegate/vision](src/safegate/vision) | Suy luận, ghép PPE, theo dõi và xuất video |
| [src/safegate/core](src/safegate/core) | Vạch ảo, tổng hợp quan sát và quy tắc cảnh báo |
| [web/media](web/media) | Giao diện nhận diện và xử lý thư mục |
| [scripts](scripts) | Khởi động web, demo, huấn luyện và đánh giá |
| [dashboard.py](dashboard.py) | Dashboard Streamlit |
| [tests](tests) | Kiểm thử Python và JavaScript |
| [docs](docs) | Tài liệu kỹ thuật và các mốc đánh giá |

Xem thêm [đánh giá thời gian thực](docs/review/REALTIME_OPTIMIZATION_REPORT.md), [thư viện bên thứ ba](docs/THIRD_PARTY.md) và [các giới hạn](docs/BLOCKERS.md).
