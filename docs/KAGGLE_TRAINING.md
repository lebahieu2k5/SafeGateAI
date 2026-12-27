> Tên tài khoản và mã phiên riêng đã được thay bằng ví dụ. Dùng mã phiên từ nhật ký trên máy bạn cho các lệnh tải kết quả.

# Huấn luyện PPE trên Kaggle

Workflow gửi một kernel private, gắn SH17 của tác giả và ghi nhật ký phiên dưới data/pipeline_state.json. SH17 được đọc ở Kaggle. Gold và các video kiểm tra chỉ được đọc tại laptop. Dataset trong data/raw_videos không thuộc luồng này.

## Chuẩn bị một lần

| Bạn làm | Script làm |
|---|---|
| Tạo hoặc đăng nhập tài khoản Kaggle, bật quyền GPU/internet theo hướng dẫn tài khoản (gồm xác minh điện thoại nếu Kaggle yêu cầu). | Khai báo kernel private và accelerator từ cấu hình. Kernel kiểm tra nvidia-smi và Torch CUDA. |
| Mở trang SH17 của tác giả, đọc giấy phép và điều khoản Pexels, chấp nhận điều khoản tải hoặc sử dụng nếu Kaggle yêu cầu. | Attach đúng dataset slug. Giữ train và val của tác giả, kiểm tra nhãn và trùng ảnh mẫu. |
| Điền username vào owner trong configs/kaggle.yaml. Đăng nhập qua `kaggle auth login` hoặc cấu hình credential bằng cơ chế chính thức ngoài repo. | Chỉ kiểm tra credential có tồn tại. Kaggle CLI tự xử lý đăng nhập. Gói không chứa credential, dữ liệu, video hoặc gold. |
| Chuẩn bị gold đã duyệt trong data/inbox/gold. Nhãn dùng đúng ID của configs/class_map.yaml. Có thể thêm data.yaml khai báo names để kiểm tra thứ tự lớp. | Kiểm SHA-256 và xuất xứ phiên chạy, đánh giá gold bằng CPU trên bản staging cục bộ và giữ kết quả val trong cột riêng. |

[SH17 chính thức](https://www.kaggle.com/datasets/mugheesahmad/sh17-dataset-for-ppe-detection) · [Trang API Kaggle](https://www.kaggle.com/settings/api) · [Tài liệu kỹ thuật và giới hạn đã tra cứu](kaggle_notes.md)

## Các lệnh PowerShell

```powershell
.\.venv\Scripts\python.exe -m pip install -e . -r requirements-kaggle.txt
.\.venv\Scripts\kaggle.exe auth login
.\.venv\Scripts\kaggle.exe quota

# Gói offline, chạy được trước khi điền owner
.\.venv\Scripts\python.exe scripts/kaggle_train.py --dry-run

# Một epoch trên tập con SH17 ở Kaggle, không dùng để chọn model
.\.venv\Scripts\python.exe scripts/kaggle_train.py --smoke --experiments E1

# Phiên huấn luyện chính
.\.venv\Scripts\python.exe scripts/kaggle_train.py --experiments E1,E2
.\.venv\Scripts\python.exe scripts/kaggle_train.py --status --experiments E1,E2
.\.venv\Scripts\python.exe scripts/kaggle_train.py --fetch --experiments E1,E2

# Sau khi phiên cha hoàn tất và đã ghi output, nối một phiên nếu cần
.\.venv\Scripts\python.exe scripts/kaggle_train.py --resume-chain --experiments E1,E2

# Sau khi đã xử lý lỗi hoặc quota của phiên trước
.\.venv\Scripts\python.exe scripts/kaggle_train.py --retry --experiments E1,E2
```

Giữ nguyên tập thí nghiệm và cờ smoke khi hỏi status/fetch của một phiên smoke. Trạng thái và mã run do script lưu tự động. Mỗi lần nối dùng slug mới và gắn output từ kernel cha cùng tài khoản. Kernel kiểm tra SHA-256 và fingerprint của cấu hình/mã trước khi đọc checkpoint. Mốc .done cho phép mang kết quả hoàn tất sang phiên tiếp theo. Cơ chế attach và resume chưa chạy thật trên Kaggle trong phiên review này.

Phiên Kaggle có ngân sách riêng theo session_seconds và finalize_seconds. Bên laptop có cửa sổ theo dõi ngắn. Hết cửa sổ theo dõi thì chạy lại --status hoặc --fetch. Nếu lỗi hoặc hết quota, xem data/cloud_results/<run>/logs, kiểm tra quota, accelerator, quyền truy cập SH17, và internet. Script phân loại lỗi và tránh bấm gửi lại khi vẫn thấy phiên đang chạy. Nếu không thể nối qua kernel_sources, dùng hai lệnh riêng với --experiments E1 và --experiments E2 và giữ mỗi thí nghiệm trong một phiên.

## Nhập lại và so sánh

Output nằm trong data/cloud_results/<run>/safegate-results. RUN_REPORT.md ở thư mục cha và bảng so sánh nằm trong data/cloud_results/experiments.csv. Mỗi hàng ghi phiên, commit, seed, phiên bản, tham số, thiết bị, nguồn val và các cột gold/FPS nếu đã đo. Các mục val dùng nhãn “val SH17 (không phải gold)”. Lần smoke không được đánh giá gold hoặc tích hợp.

Để đánh giá lại khi vừa chuẩn bị xong gold, cài gói CPU đã ghim rồi nhập lại đúng mã run.

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 torchvision==0.24.1 -r kaggle/kernel/requirements.txt
$run = 'THAY_BANG_MA_RUN'
.\.venv\Scripts\python.exe scripts/import_results.py "data/cloud_results/$run/safegate-results" --run-id $run
```

Importer chỉ dùng checkpoint đã được xác minh từ phiên private có trong nhật ký. Khi có gold, nó kiểm tra lớp thực trong PT và ONNX trước khi đo. Điểm gold dưới 0,70 bị chặn. Model vượt ngưỡng vẫn cần kiểm thử video có đáp án cho cảnh báo, SQLite, ảnh bằng chứng và chống lặp. Hiện demo chưa nối snapshot riêng tư vào vòng cảnh báo. Workflow giữ nguyên trọng số đang dùng và ghi rõ trạng thái trong RUN_REPORT.md. [Các hạng mục bị chặn](BLOCKERS.md)

## Kiểm tra cục bộ

Sau khi cài gói CPU trên, chạy .\.venv\Scripts\python.exe scripts/kaggle_smoke.py. Công cụ tạo fixture và chạy một epoch YOLO11n, val, ONNX Runtime và SHA-256. Toàn bộ đầu ra nằm trong thư mục dist có marker SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO.
## Ứng viên YOLO26n trên SH17

Thí nghiệm `E3` khởi tạo từ `yolo26n.pt`, dùng cùng tập chia và ánh xạ SH17 với `E1` (YOLO11n). Bộ nhãn YOLO dùng lại được khi đường dẫn, thứ tự lớp và tập chia phù hợp. Checkpoint YOLO11 vẫn dành cho kiến trúc YOLO11. Tệp `best.onnx` của E3 được xuất từ `best.pt` sau huấn luyện. Giấy phép model xem tại [Ultralytics YOLO26](https://docs.ultralytics.com/models/yolo26/).

```powershell
./.venv/Scripts/python.exe scripts/kaggle_train.py --experiments E3 --smoke
./.venv/Scripts/python.exe scripts/kaggle_train.py --experiments E3 --smoke --status
./.venv/Scripts/python.exe scripts/kaggle_train.py --experiments E3 --smoke --fetch
./.venv/Scripts/python.exe scripts/kaggle_train.py --experiments E3
./.venv/Scripts/python.exe scripts/kaggle_train.py --experiments E3 --resume-chain
```

Mỗi phiên E3 giới hạn 30 phút gồm đóng gói kết quả. Với phiên huấn luyện chưa đủ epoch, nối từ checkpoint E3 đã xác minh. ONNX E3 hỗ trợ kích thước động để web dùng các kích thước quét hiện có. Sau khi E3 hoàn tất, dùng `scripts/run_media_web.py --model data/cloud_results/<run_id>/safegate-results/E3/best.onnx --port 8766` để nghiệm thu cạnh model mặc định.

Giữ ảnh cục bộ `005298…jpg`, `005300…jpg` và `005304…jpg` trong `data/raw_videos/testttt/` làm ca xem lại. Việc các ảnh này thuộc tập train của phiên YOLO11 cũ chưa được xác nhận. Chỉ dùng chúng để đối chiếu trực quan. Đánh giá độ chính xác cần bộ gold độc lập, nhãn đã kiểm và cùng quy trình cho hai model. Báo riêng mAP validation, recall mũ/áo trên gold và thời gian xử lý thực tế của web.

Kiểm tra kỹ thuật ngày 2026-12-09 chạy một epoch với fixture tại `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_yolo26n_run-3595`. Kernel xuất ONNX, kiểm checksum và adapter web đọc được artifact trên CPU ở 320, 416, 640 và 768 px. Đây là kiểm tra tương thích bằng dữ liệu giả.

Ngày 2026-12-09 đã gửi smoke `example-owner/safegate-sh17-run` và phiên huấn luyện `example-owner/safegate-sh17-run`. Cả hai phiên được Kaggle xác nhận chạy. Chưa có kết quả gold cho phép kết luận về độ chính xác, chưa có ONNX sản phẩm được dùng làm mặc định. Sau khi nghiệm thu model mới, đối chiếu đường dẫn model mặc định, pose, dữ liệu train, lịch sử phiên và bản dự phòng trước khi xác định tệp có thể dọn.

Đã nhập kết quả smoke một epoch vào `data/cloud_results/run-79024`. Báo cáo phiên và checksum nằm trong thư mục này. Model pose mặc định chuyển sang `yolo26n-pose.pt` từ bản phát hành Ultralytics v8.4.0. Quét thường và quét kỹ đã chạy qua API web với ảnh `005304…jpg`.

Phiên toàn tập `run-57468` chạm giới hạn 30 phút trong epoch đầu sau khi quét tập ảnh và nhãn. Phiên thử lại `run-1862` dùng seed hiện có, tối đa 600 ảnh cho mỗi tập SH17, 8 epoch và 512 px. Báo cáo của phiên này cần ghi rõ phạm vi tập con. Web vẫn dùng trọng số PPE cũ trong thời gian chờ artifact E3 huấn luyện hoàn tất.

Phiên `run-1862` xuất và xác minh được ONNX sau 3/8 epoch. Recall mũ và áo đều bằng 0 theo `data/cloud_results/run-1862/safegate-results/E3/metrics.json` trên validation tập con SH17. Trong lượt đối chiếu cục bộ ở ngưỡng 0,35 và cùng YOLO26n-Pose, YOLO11n cho số hộp mũ/áo lần lượt là 4/0, 4/0 và 1/1 trên ba ảnh `005298`, `005304`, `005310`. ONNX YOLO26n cho 0/0 trên cả ba ảnh. Đây là kiểm tra chức năng trên ví dụ cục bộ, chưa phải đánh giá gold. Giữ cấu hình mặc định và tiếp tục phiên `run-11105` từ checkpoint E3.

Phiên `run-11105` có 600 ảnh train với 1.042 hộp người, 61 hộp mũ và 51 hộp áo. Recall validation của mũ là 0,98% và áo là 0% sau 5/8 epoch. Số liệu lấy từ `dataset_stats.csv` và `E3/metrics.json` của phiên này.

Chiến dịch E3 mới `run-68463` khởi tạo lại từ YOLO26n pretrained và đặt mục tiêu 20 epoch qua nhiều phiên nếu cần. Trong tối đa 600 ảnh train, tối đa ba phần tư vị trí được cấp luân phiên cho ảnh có áo và ảnh có mũ. Phần còn lại lấy theo thứ tự xáo trộn của seed hiện có. Tập validation vẫn được lấy theo seed và giới hạn cũ từ split validation chính thức. Cấu hình và chiến lược lấy mẫu đi cùng hash của phiên. Tiếp tục chuỗi bằng `--experiments E3 --resume-chain` khi kết quả của phiên hiện tại đã được xác minh.

## YOLO26n trên bộ ảnh PPE đã có

Chạy `scripts/kaggle_train.py --experiments E3 --legacy-ppe` để dùng bộ Kaggle riêng tư `test-t2`. Phiên `run-95003` khởi tạo từ `yolo26n.pt`; checkpoint YOLO11n được dùng làm mốc so sánh. YAML trên bộ ảnh cũ xác định ID 8 và 9, được đổi thành 0 và 1 trong YAML huấn luyện mới. Đối chiếu bản cục bộ `data/raw_videos/thu` bằng cách lấy mẫu seed 42 cho 900 ảnh train có 1.785 hộp mũ và 541 hộp áo, 380 ảnh validation có 669 hộp mũ và 174 hộp áo. Đã kiểm SHA-256 giữa hai tập được chọn. Tập test cũ thiếu nhãn mũ và áo, nên không dùng làm bộ kiểm tra định lượng. Dùng cùng tùy chọn `--legacy-ppe` khi tải hoặc nối phiên này.

Ngày 2026-12-10, `run-33370` hoàn tất fine-tune 12 epoch từ `run-95003` và xuất `best.pt`, `best.onnx`, cấu hình cùng metrics. Lệnh dưới đây lấy lại đúng phiên đã ghi trong nhật ký cục bộ. Kết quả nằm trong `data/cloud_results/run-33370/safegate-results/E3`.

```powershell
.\.venv\Scripts\python.exe scripts/kaggle_train.py --experiments E3 --fine-tune-legacy --fetch
```

Chỉ `best.pt` của cùng kiến trúc dùng để khởi tạo lượt huấn luyện mới. File `best.onnx` là bản chạy suy luận. Kết quả lựa chọn model trên cùng bộ ảnh validation được ghi ở [Quyết định kỹ thuật](DECISIONS.md#chọn-checkpoint-yolo26n-ppe-cho-web-cục-bộ).

### Fine-tune từ `best.pt` xuất thủ công

Hai phiên `run-69661` và `run-63893` sử dụng bản `data/kaggle_results/ppe_train_yl26n/best.pt` được cung cấp ngày 2026-12-10. Hồ sơ SHA-256 cục bộ tại `dist/ppe_seed_run-15396.json`. Dataset khởi tạo riêng tư trên Kaggle chỉ chứa checkpoint này. Kernel kiểm tra SHA-256 trước khi mở. Ảnh train/validation dùng bản `test-3` đã có trên Kaggle và giữ ID 8 cho `helmet`, 9 cho `safety_vest`. Tập train có thêm lượt lấy mẫu cho 165 ảnh có áo nhỏ. Chỉ lấy mẫu lại tập train.

Phiên đầu dùng trainer mặc định, dựng lại đầu nhận diện từ YAML và chỉ chuyển được 612/708 tensor tương thích. 96 tensor lệch kích thước ở hai nhánh phân loại. Phiên `run-63893` dùng trực tiếp bản sao mô hình đã nạp. Kiểm thử trước khi gửi xác nhận cả 708 tensor bằng nhau và `end2end=False` đúng như checkpoint nguồn. Các lệnh bên dưới dùng để theo dõi hoặc tải lại phiên có sửa lỗi.

```powershell
.\.venv\Scripts\python.exe scripts/kaggle_train.py --experiments E3 --fine-tune-seed dist/ppe_seed_run-15396.json --status
.\.venv\Scripts\python.exe scripts/kaggle_train.py --experiments E3 --fine-tune-seed dist/ppe_seed_run-15396.json --fetch
```

### Bộ PPE bốn lớp `test-4`

Phiên riêng tư `run-73354` huấn luyện từ `data/kaggle_results/ppe_train_yolo26n/best.pt`. Dataset khởi tạo chỉ chứa checkpoint và được gắn cùng bộ ảnh `test-4` đã có trên Kaggle. Bộ ảnh test cục bộ từ `data/video_raw/ppe_4class_clean.zip` chỉ dùng sau khi train. Hồ sơ của checkpoint nguồn là `dist/ppe_seed_run-93240.json`.

```powershell
.\.venv\Scripts\python.exe scripts/kaggle_train.py --four-class --fine-tune-seed dist/ppe_seed_run-93240.json --status
.\.venv\Scripts\python.exe scripts/kaggle_train.py --four-class --fine-tune-seed dist/ppe_seed_run-93240.json --fetch
```
