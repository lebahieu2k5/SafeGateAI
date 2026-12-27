# Rà soát nhận diện PPE của SafeGate AI

Ngày 10/12/2026

## Kết luận

Web cổng 8765 dùng **YOLO26n bốn lớp** từ `data/kaggle_results/ppe_train_yolo26n/best.onnx`. Kiểm tra trên 619 ảnh test cho thấy `no_helmet` có recall thấp nhất (72,09%). Ở tầng nghiệp vụ, việc bỏ qua hộp PPE có hai người cùng khớp từng tạo cảnh báo thiếu giả. Thứ tự các hộp người cũng có thể làm đổi ID, còn phiếu thiếu PPE từ những khung cũ có thể tạo sự kiện sai lúc qua vạch. Ba lỗi đã được tái hiện bằng kiểm thử và sửa tại logic gắn PPE, tracker và Rule Engine. Mô hình, giao diện và cơ sở dữ liệu hiện tại được giữ nguyên.

## Luồng xử lý

```mermaid
flowchart TD
  U[Ảnh, video, camera trong trình duyệt] --> J[JPEG 92% khi lấy mẫu video và camera]
  J --> A[API detect cục bộ]
  A --> M[YOLO26n PPE và YOLO26n Pose]
  M --> Z[Gắn PPE vào vùng đầu hoặc thân trên]
  Z --> T[Tracking và bỏ phiếu cho luồng video]
  T --> R[Hiển thị hộp, trạng thái và kết quả xuất]
  O[OpenCV đọc nguồn của demo cổng] --> G[Suy luận PPE, pose và tracker tâm hộp]
  G --> C[Vạch ảo và đồng thuận khung hiện tại với lịch sử]
  C --> E[Cảnh báo cục bộ và sự kiện SQLite]
  E --> D[API sự kiện và dashboard]
```

Web kiểm tra ảnh, video và camera theo khung hình. Demo cổng dùng chân giữa hộp người để nhận diện việc qua vạch và là tiến trình có Rule Engine, cảnh báo và lịch sử. Trong web, JavaScript gửi tuần tự từng khung video và backend chỉ xử lý một yêu cầu suy luận tại một thời điểm. OpenCV giải mã JPEG thành BGR. Ultralytics đổi màu và resize có letterbox, sau đó trả tọa độ hộp về khung nguồn. Tọa độ suy luận trên vùng cắt được cộng lại độ lệch trước khi ghép với ảnh gốc. Streaming dùng ID theo dõi để làm mượt hộp, vẫn hỗ trợ dữ liệu thiếu ID.

Trạng thái nội bộ `present` tương ứng COMPLIANT, `missing` tương ứng VIOLATION và `unknown` tương ứng UNKNOWN cho từng loại PPE. Với model bốn lớp, cần tín hiệu âm tính gắn duy nhất với đúng vùng để báo thiếu. Hộp có thể thuộc hai người, vùng quan sát kém, tín hiệu mâu thuẫn và thiếu số phiếu đều có thể giữ trạng thái chưa rõ. Khi qua vạch, trạng thái cần khớp giữa phiếu tổng hợp và khung hiện tại. Sự kiện đi qua trước khi tích đủ phiếu vẫn được đánh giá theo bằng chứng tại thời điểm vượt vạch.

## Checkpoint và cấu hình

| ID | Tên trong PT, ONNX và YAML | Vùng đối chiếu |
|---:|---|---|
| 0 | helmet | Mũ trên đầu |
| 1 | no_helmet | Đầu không đội mũ |
| 2 | vest | Áo bảo hộ trên thân trên |
| 3 | no_vest | Vùng thân trên thiếu áo bảo hộ |

- Kiểm tra ZIP CRC của `best.pt`, cấu trúc ONNX và SHA-256 của hai tệp. Checkpoint ghi `yolo26n.yaml`, scale `n`, đầu Detect xuất theo chế độ dùng NMS. ONNX đầu vào cố định 640 × 640 và web chạy bằng CPUExecutionProvider. Model pose là `models/yolo26n-pose.pt`; đường suy luận thông thường dùng cỡ pose 416.
- SHA-256 của `best.onnx` là `cefc813b851ee5a8920051258b6afabaafd28659b64bd193440691a5e3092189`. SHA-256 của `best.pt` là `cd38f777e83824d8d24387930ec55c671adea85a830ba53d230c506474e881bc`. Trình xuất trong metadata là Ultralytics 8.4.231. Môi trường kiểm tra cục bộ dùng Ultralytics 8.4.60 và ONNX Runtime 1.26.0.
- Mô hình PPE được nạp đầu phiên. Ngưỡng NMS là IoU 0,50. Bằng chứng có PPE gắn người dùng ngưỡng 0,35, bằng chứng thiếu dùng 0,50. Thanh trên web áp dụng cho hộp PPE chưa gắn với người. Webcam có thể quét thêm tối đa một vùng đầu khi cần, áp dụng ngưỡng 0,45 cho ứng viên `no_helmet` trên vùng cắt, kèm kiểm tra hình học và bỏ phiếu.
- Các lượt thử cỡ ảnh trước đây trên video thực được ghi trong `docs/DECISIONS.md`. Bản gốc 640 xác nhận thiếu mũ ở 14/21 khung đầu, so với 11/21 của bản gốc xuất động thử ở 416 và 6/21, 8/21, 9/21 của một ứng viên fine-tune ở 416, 512, 640. Giữ 640 cho checkpoint đang triển khai dựa trên mức nhận diện trong cảnh ưu tiên này.

## Dữ liệu và nhãn

| Tập | Ảnh | helmet | no_helmet | vest | no_vest |
|---|---:|---:|---:|---:|---:|
| Train | 4.305 | 5.973 | 3.624 | 4.371 | 5.007 |
| Validation | 1.234 | 1.705 | 1.031 | 1.246 | 1.430 |
| Test | 619 | 852 | 516 | 624 | 713 |

Đọc 6.158 cặp ảnh–nhãn trong kho ZIP cục bộ và kiểm tra ảnh giải mã được, tọa độ hữu hạn, hộp hợp lệ và ID 0–3. Kiểm tra SHA-256 không thấy ảnh trùng byte. Hồ sơ chuẩn bị dữ liệu ghi 1.917 cặp gần trùng được kiểm tra bằng dHash và sai số ảnh thu nhỏ. Việc kiểm tra theo phiên camera vẫn cần manifest nguồn để xác nhận cách tách các khung liền kề. Kiểm tra trực quan tám ảnh cho thấy các lớp nhìn chung khớp vùng mục tiêu. Trong train, diện tích trung vị của hộp `no_helmet` là 0,31% ảnh, so với 0,79% của `helmet`. Có 2.328 hộp dưới 0,1% diện tích và 9 hộp trên 50%. Đây là nhóm ưu tiên kiểm tra bằng mắt.

## Đánh giá detector trên ảnh tĩnh

Tính trên 619 ảnh test, cỡ đầu vào 640, khởi đầu lấy ứng viên ở ngưỡng 0,001 qua Ultralytics. Precision và recall của bảng là kết quả do trình đánh giá Ultralytics báo. Hai cột AP tính theo IoU. Đây là kết quả hộp phát hiện ở tập test của bộ dữ liệu hiện có.

| Lớp | Precision | Recall | AP50 | AP50–95 |
|---|---:|---:|---:|---:|
| helmet | 89,42% | 83,69% | 89,90% | 51,22% |
| no_helmet | 84,24% | 72,09% | 78,47% | 43,71% |
| vest | 89,49% | 84,94% | 91,94% | 62,88% |
| no_vest | 86,58% | 80,22% | 86,09% | 46,21% |
| Trung bình | 87,43% | 80,23% | 86,60% | 51,00% |

Một phép đo riêng ghép hộp dự đoán với một nhãn cùng lớp tại IoU ≥ 0,50. TP là hộp đúng, FP là hộp dự đoán dư hoặc sai, FN là nhãn bị bỏ sót.

| Lớp | Ngưỡng | TP | FP | FN |
|---|---:|---:|---:|---:|
| helmet | 0,35 | 727 | 95 | 125 |
| vest | 0,35 | 538 | 74 | 86 |
| no_helmet | 0,35 | 383 | 84 | 133 |
| no_helmet | 0,50 | 362 | 54 | 154 |
| no_vest | 0,35 | 588 | 106 | 125 |
| no_vest | 0,50 | 546 | 64 | 167 |

Hạ ngưỡng cho toàn bộ `no_helmet` từ 0,50 xuống 0,35 tìm thêm 21 hộp đúng nhưng sinh thêm 30 hộp sai. Giữ ngưỡng vận hành hiện tại. Dữ liệu gốc của phép đo nằm trong `dist/ppe_audit_dataset.json`, `dist/ppe_audit_thresholds.json` và `dist/ppe4_verified/metrics_full_review.json`.

Sau khi khởi động lại cổng 8765, API quét kỹ ảnh `005311` trả 3 hộp mũ và 1 hộp áo, so với 0 mũ và 0 áo trong ảnh lỗi trước đó. Ảnh `005406` trả 2 mũ và 2 áo. Ảnh `005363` trả 4 mũ và 3 áo nên vẫn bỏ sót một áo so với ảnh nhãn tham chiếu người dùng gửi.

## Kết quả video và API webcam

| Kiểm tra | Quan sát |
|---|---|
| OpenCV, video thực, mẫu 125 ms đến 2,6 giây | 0/21 khung hiện mũ giả. Sau bỏ phiếu, 14/21 khung xác nhận thiếu mũ và 7 khung còn chưa rõ. |
| OpenCV, đoạn có mũ và áo thật từ 2,75 giây | Mũ và áo xuất hiện trong 58/58 khung. Có 54 lượt trạng thái mũ `present`, 44 `unknown` và 12 `missing` tính trên tất cả hộp người. Cần nhãn cho từng người để phân định cảnh báo sai và đúng. |
| API webcam, 21 khung đầu trần được cắt giả lập góc nhìn cận | Cùng chuỗi đầu vào đạt 15/21 khung thiếu mũ với `camera=true`, so với 0/21 khi gửi theo luồng video từ tệp. Hai đường đều dùng cùng checkpoint. Bước quét xác minh vùng đầu theo chế độ camera tạo khác biệt. |
| API webcam, 8 khung thật có mũ từ đoạn sau | Mũ xuất hiện trong 8/8 khung. |
| Rule Engine, tracking và vạch ảo | Kiểm thử tổng hợp cho thấy cảnh báo dùng bằng chứng hiện tại, người mất khỏi khung được theo dõi theo quy tắc hết hạn, và hộp PPE có nhiều người cùng khớp không tạo vi phạm. |

Hai phép thử webcam gửi JPEG đến API trên cổng 8766. Log có ID khung trùng giữa lần suy luận, tracker và phản hồi. Phép thử hộp theo người với nhãn độc lập, chuyển động nhanh, ánh sáng yếu, cúi đầu và camera thật tại cổng còn thiếu.

## Thay đổi và hồi quy

| Tệp | Thay đổi |
|---|---|
| `src/safegate/vision/combined_ppe.py` | Giữ bằng chứng PPE chưa gắn duy nhất ở trạng thái chưa rõ để tránh báo thiếu giả cho người đứng sát nhau. |
| `src/safegate/vision/tracker.py` | Ghép một đối một theo khoảng cách nhỏ nhất trước, với thứ tự ưu tiên ổn định khi bằng khoảng cách. |
| `src/safegate/core/gate.py` | Yêu cầu tín hiệu hiện tại khớp trạng thái đã bỏ phiếu khi qua vạch. |
| `src/safegate/vision/ppe_warnings.py`, `src/safegate/vision/media_web.py`, `web/media/motion.js` | Trả `track_id` cho người trên luồng video khi có ID. Làm mượt theo ID và giữ cách ghép cũ cho dữ liệu chưa có ID. |
| `src/safegate/vision/detector.py`, `src/safegate/vision/pipeline.py`, `scripts/run_media_web.py`, `scripts/run_demo.py` | Thêm theo dõi chẩn đoán theo frame. Demo có thể dùng model bốn lớp đã xác minh và pose trong chế độ `--ppe-warnings`. |
| `tests/test_core.py`, `tests/test_tracker_detector.py`, `tests/test_explicit_ppe.py`, `tests/test_demo_lifecycle.py`, `tests/media_motion.test.cjs` | Hồi quy cho đổi ID, phiếu cũ qua vạch, hộp mơ hồ, bốn tổ hợp PPE độc lập, nạp model và làm mượt khi đổi người. |

Tracker tâm hộp vẫn có thể đổi ID khi hai người đi cắt ngang nhau hoặc che khuất lâu. Chi phí ghép tăng theo số cặp ứng viên trong cửa sổ khoảng cách, với tối đa O(P × T) để sinh cặp và O(K log K) để sắp xếp K cặp. Suy luận PPE và pose chiếm phần lớn thời gian trên clip đo.

Bộ kiểm thử toàn dự án có 187 bài Python và 5 bài JavaScript đạt. Coverage Python là 89%. Ruff, mypy, Bandit và dry-run chuẩn bị dữ liệu/Kaggle hoàn tất. Pytest ghi một cảnh báo deprecation từ Starlette TestClient. Giao diện cổng 8765 và API nhận diện được chạy lại với checkpoint mặc định, debug tắt.

## Hiệu năng CPU

Đo `docs/optimize/benchmark.py baseline` trước sửa và `docs/optimize/benchmark.py after` sau sửa. Mỗi bên chạy năm tiến trình độc lập trên chín khung đầu của `videoplayback.mp4`, bỏ một khung làm nóng, debug tắt. Số trong bảng là trung bình ± độ lệch chuẩn mẫu. Tệp CSV và từng lượt nằm trong `dist/optimize`. Hai lượt dùng cùng checkpoint, cùng clip và cho cùng mã SHA-256 đầu ra trên các khung đo.

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Nhận diện | 226,65 ± 8,21 ms/khung | 250,80 ± 24,51 ms/khung |
| Đọc và nhận diện | 4,38 ± 0,18 FPS | 4,00 ± 0,35 FPS |
| Đỉnh RAM lấy mẫu | 521,37 ± 0,47 MiB | 521,96 ± 0,90 MiB |

Lượt sau chậm hơn trong phép đo này. Các lượt chưa được xen kẽ và độ lệch chuẩn sau sửa cao hơn, vì vậy chưa xác định được phần chênh lệch do thay đổi mã. Phép đo bao gồm đọc và suy luận khung, chưa bao phủ độ trễ browser, camera và xuất video.

## Lệnh chạy và tái kiểm tra

Từ `D:hoc_sau`, khởi chạy web tại `http://127.0.0.1:8765`.

```powershell
..venvScriptspython.exe scripts/run_media_web.py
```

Mở bản kiểm tra thu log trên cổng khác. Log gồm ID khung, hộp model trả về trước khi gắn người, ID theo dõi, trạng thái và lý do, độ trễ và FPS ước tính từ suy luận. Log phát hiện giữ ngưỡng ứng viên của mỗi lượt quét. Phép đo ngưỡng ngoại tuyến dùng ngưỡng thu rộng hơn.

```powershell
..venvScriptspython.exe scripts/run_media_web.py --port 8766 --debug-ppe
..venvScriptspython.exe scripts/run_demo.py --source data/raw_videos/videooo/videoplayback.mp4 --ppe-warnings --no-display --no-sound --max-frames 24 --db=
..venvScriptspython.exe -m pytest --timeout=30 --basetemp dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_pytest --cov=safegate --cov-branch
node --test tests/*.test.cjs
..venvScriptspython.exe docs/optimize/benchmark.py after
```

Các lệnh đo trực tiếp trong lượt rà soát dùng `dist/ppe4_eval.py <best.onnx> full_review`, `dist/review_ppe_thresholds.py`, `dist/ppe4_video.py <best.onnx> full_review` và `dist/check_webcam_ppe_api.py 8766` cùng môi trường Python trên.

## Huấn luyện ứng viên trên Kaggle khi có dữ liệu đã rà nhãn

1. Trong notebook riêng tư, gắn bộ dữ liệu bốn lớp và checkpoint YOLO26n đã được xác minh. Đối chiếu các đường dẫn `images/train`, `images/val`, `images/test` của `data_4class.yaml` và giữ thứ tự bốn lớp. Tách theo nguồn clip hoặc phiên camera. Giữ bộ ảnh và video gold cục bộ.
2. Soát trước các nhãn đầu trần nhỏ, mũ ở góc nghiêng, áo che khuất và người đứng sát. Bổ sung ảnh đã gán nhãn từ các phiên khác với tập đánh giá. Tạo biến thể từ bản dữ liệu hiện có để giữ nhãn gốc. Thử augmentation vừa phải cho ánh sáng và thay đổi kích thước, đo riêng hiệu quả với mũ nhỏ.
3. Fine-tune từ `best.pt` YOLO26n để có đường so sánh. Bắt đầu ở 640, giữ seed và split cố định, theo dõi AP và recall từng lớp trên validation, chọn epoch theo validation. Workflow tổng quát của repo có hướng dẫn trong `docs/KAGGLE_TRAINING.md`. Chạy trong phiên GPU riêng với kết quả ở thư mục ứng viên.
4. Xuất `best.onnx` từ `best.pt` ứng viên, giữ kèm cấu hình, `results.csv` và SHA-256. Đánh giá test ở cùng điều kiện, rồi đo trên gold cục bộ, bao gồm FP sự kiện trên các lượt qua vạch tuân thủ và FN trên các lượt vi phạm. So sánh thêm tốc độ/RAM trên máy đích. Chỉ thay model chạy web sau khi ứng viên đạt trên nhóm ca ưu tiên.

Không gửi job huấn luyện mới trong lượt này. Các video từ cổng, thử camera vật lý, Recall theo sự kiện và False Alarm Rate còn cần nhãn độc lập và phép thử tại nơi lắp camera. Tối thiểu nên ghi đủ các tổ hợp PPE, cảnh xa, quay nghiêng/cúi, che khuất, tối, chuyển động nhanh và qua vạch với nhiều người.
