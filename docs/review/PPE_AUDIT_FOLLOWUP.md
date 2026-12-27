# Audit bổ sung SafeGate AI

## Phát hiện trước khi sửa

| Phát hiện | Bằng chứng và tác động | Hướng xử lý |
|---|---|---|
| Quét vùng ảnh có thể ghép lại một hộp mũ hoặc áo từ lượt quét toàn ảnh dù kết quả vùng báo thiếu cùng PPE | `detailBoxes()` trong `web/media/app.js` chỉ đối chiếu các hộp PPE dương tính. Kết quả có thể hiện hai nhãn mâu thuẫn ở cùng vùng. | Thêm hồi quy và đối chiếu cảnh báo theo vùng trước khi giữ hộp cũ. |
| Tổng độ phân giải yêu cầu ở camera và kích thước JPEG khác nhau theo thiết kế | `getUserMedia` dùng ràng buộc lý tưởng, `videoWidth/videoHeight` đọc độ phân giải thực và canvas lấy mẫu giới hạn cạnh dài ở 640. Preview CSS có thể cắt mép để lấp đầy khung 90% × 70%. | Kiểm lại dữ liệu API, giữ cấu hình và layout hiện hành theo yêu cầu mới nhất. |
| Quét kỹ ảnh tĩnh không tự tăng đầu vào PPE ONNX | `explicit_predictions()` yêu cầu 768 với pose, còn `UltralyticsDetector.detect()` giữ đúng đầu vào cố định của ONNX 640. | Đo ROI cục bộ trên các ảnh khó trước khi quyết định có nên bật thêm trong quét kỹ. |
| Model hai người đứng sát và che khuất lâu còn giới hạn | Tracker dùng khoảng cách tâm chân, PPE bốn lớp yêu cầu có một người khớp duy nhất. | Giữ nguyên lối xử lý trên camera, thử các ca biên qua kiểm thử và ghi lại giới hạn. |

Báo cáo trước đã ghi kiểm tra CRC, SHA-256, nhãn và mAP trên 619 ảnh. Vòng này kiểm lại tương đương suy luận PT/ONNX trên một bộ ảnh cố định và thử ngưỡng trên tập validation riêng. [Báo cáo ngày 10/12](PPE_REVIEW_2026-12-10.md)

## Đường xử lý đã đối chiếu

| Chế độ | Lấy khung | Suy luận và hậu xử lý |
|---|---|---|
| Ảnh tĩnh trên web | Canvas giữ tỷ lệ, cạnh dài tối đa 1280, JPEG chất lượng 0,92 | OpenCV giải mã BGR, Ultralytics chuyển RGB/letterbox cho PPE 640. Bản quét kỹ tăng cỡ pose lên 768. Hộp được trả về hệ tọa độ khung gốc rồi chuẩn hóa 0–1. |
| Video từ tệp trên web | Canvas giữ tỷ lệ, cạnh dài tối đa 640, JPEG chất lượng 0,92 | Khung từ mốc phát hiện tại, pose 416 và PPE 640. ID theo dõi và bộ bỏ phiếu theo từng phiên giúp ổn định hiển thị. |
| Camera realtime | Yêu cầu camera lý tưởng 640 × 480. JavaScript đọc `videoWidth/videoHeight` thực, giữ tỷ lệ khi tạo JPEG 0,92 cạnh dài tối đa 640. | Cùng đường tiền xử lý, đánh dấu `camera=true` để kiểm tra vùng đầu/ngực khi cần. Khung xem trước 90% × 70% có thể cắt viền khi vẽ bằng CSS. Khung gửi API vẫn là toàn bộ ảnh camera. |
| Xuất video thư mục | OpenCV giải mã, làm tròn kích thước chẵn, giữ cạnh dài tối đa khoảng 640. | PPE và pose trên các khung lấy mẫu 4 hoặc 8 lần/giây. Voter riêng cho mỗi video. Ghi WebM có lớp phủ; khung đã đúng kích thước được dùng trực tiếp. |
| Demo cổng | OpenCV đọc nguồn, tọa độ vạch quy đổi theo khung. | Suy luận, ghép track ID, kiểm trạng thái khung vượt vạch cùng phiếu tích lũy, rồi phát cảnh báo và ghi SQLite theo cấu hình. API lịch sử và dashboard đọc từ SQLite. |

Trình duyệt gửi JPEG dạng bytes, tối đa một yêu cầu nhận diện đang chờ mỗi phiên trang. Backend dùng chung một khóa suy luận và giới hạn bộ nhớ cho số phiên tracker. PPE, pose được nạp lúc khởi động. YOLO trả hộp về hệ tọa độ đầu vào trước khi SafeGate cộng độ lệch ROI, nên các hộp vùng quét có thể đối chiếu cùng khung. Phép thử tổng hợp gửi JPEG ngang 640 × 480, ngang 640 × 360 và dọc 360 × 640. API giữ kích thước khi giải mã và hồi phục sau frame JPEG lỗi. Các số này là kích thước fixture, không phải thông số thu từ laptop hoặc USB thật.

Camera vật lý chưa được mở trong vòng audit này nên độ phân giải thực tế, exposure, focus, cân bằng trắng, nén trên luồng thật và độ trễ đến lúc vẽ chưa được đo. Để kiểm tra trong một phiên webcam đang chạy, đọc các trường `width`, `height`, `frameRate`, `focusMode`, `exposureMode` và `whiteBalanceMode` từ `document.getElementById("video").srcObject?.getVideoTracks()[0]?.getSettings()`. Theo dõi kích thước decode qua `scan_shape` ở server chạy cổng 8766 với `--debug-ppe`.

## Kiểm chứng model và dữ liệu

- So sánh `best.pt` và `best.onnx` đã kiểm SHA-256, thứ tự lớp `helmet, no_helmet, vest, no_vest`, trên 96 ảnh giữ cố định từ validation. Cùng Ultralytics 8.4.60, CPU, 640 × 640, letterbox vuông, NMS IoU 0,50. Adapter để Ultralytics thực hiện NMS và SafeGate dùng kết quả để ghép người. Phép thử có 395 hộp ở ngưỡng thu 0,25. Cả 395 hộp ghép được giữa hai bản ở IoU ≥ 0,90. Hai bản cho cùng TP, FP và FN ở năm ngưỡng 0,25/0,35/0,45/0,50/0,60 trong mẫu này. Thời gian suy luận gồm tiền và hậu xử lý, bỏ đọc ảnh, dùng năm lượt trên cùng năm ảnh đầu. PT đạt **204,46 ± 24,53 ms/ảnh** và ONNX đạt **145,11 ± 3,97 ms/ảnh**. Kết quả không gồm pose, HTTP hay browser.
- Cấu hình lưu cùng checkpoint ghi YOLO26n, 100 epoch, batch 16, ảnh 640, optimizer auto, mosaic 1,0 và đóng mosaic 10 epoch cuối. Metadata ONNX ghi bản xuất 8.4.231. Đồ thị dùng đầu ra Detect cần NMS và đường sản phẩm không gọi thêm NMS sau khi nhận hộp. [Chi tiết checksum và tập test](PPE_REVIEW_2026-12-10.md)
- Giữ nguyên nhãn và split. Lần audit trước kiểm 6.158 cặp và không thấy ảnh trùng byte. Hồ sơ xử lý có kiểm tra ảnh gần trùng và nhóm nguồn. Điều này chưa chứng minh tách tuyệt đối theo phiên camera gốc. Bảng hình local `dist/current-ppe-audit/dataset_audit.jpg` cho thấy đầu nhỏ, nhiều người sát nhau và áo chồng nhau. Ảnh tối nhất trong mẫu là ảnh quảng cáo, không đại diện cho camera tối thật. Các nhãn hình học dùng để rà soát, chưa có xác nhận đầy đủ về bỏ nhãn từng người và tính nhất quán của `no_vest`.
- Thử lại ROI trên sáu ảnh thực `005300`, `005304`, `005311`, `005363`, `005387`, `005406`, dùng vùng pose và mô hình hiện hành. Quét lại quanh đầu kết hợp vùng thân, và thử độc lập vùng thân. Cả hai thử nghiệm chưa bổ sung áo thứ tư ở `005363` hay xác nhận PPE cho người cạnh xe ở `005300`. Vì chưa có lợi ích ở các ảnh mục tiêu, không bật thêm lượt inference trong sản phẩm.

### Ngưỡng trên 96 ảnh validation

Một nhãn được ghép tối đa một dự đoán cùng lớp tại IoU ≥ 0,50. Bảng gồm P, R, TP, FP, FN và tổng detections. Bảng đủ năm ngưỡng, từng lớp và từng file trọng số nằm trong `dist/current-ppe-audit/model_comparison.json`.

| Lớp | Ngưỡng | P | R | TP | FP | FN | Detections |
|---|---:|---:|---:|---:|---:|---:|---:|
| helmet | 0,35 | 98,37% | 93,80% | 121 | 2 | 8 | 123 |
| helmet | 0,50 | 98,33% | 91,47% | 118 | 2 | 11 | 120 |
| no_helmet | 0,35 | 78,13% | 74,63% | 50 | 14 | 17 | 64 |
| no_helmet | 0,50 | 82,69% | 64,18% | 43 | 9 | 24 | 52 |
| vest | 0,35 | 95,96% | 92,23% | 95 | 4 | 8 | 99 |
| vest | 0,50 | 97,92% | 91,26% | 94 | 2 | 9 | 96 |
| no_vest | 0,35 | 83,15% | 88,10% | 74 | 15 | 10 | 89 |
| no_vest | 0,50 | 85,37% | 83,33% | 70 | 12 | 14 | 82 |

Hạ ngưỡng `no_helmet` từ 0,50 xuống 0,35 thêm 7 hộp đúng và 5 hộp sai. Thiếu nhãn cảnh báo theo người tại cổng nên chưa có tỷ lệ báo sai sự kiện để chọn ngưỡng thấp hơn. Giữ ngưỡng sản phẩm và lớp xác minh ROI webcam hiện hành.

## Các sửa đổi đã tái hiện

1. `web/media/app.js` ưu tiên kết quả quét vùng. Khi cảnh báo mới đã được xác nhận và vùng cảnh báo phủ ít nhất một nửa hộp PPE cũ, bỏ hộp cũ trùng loại. Hộp của người cạnh bên và khác loại vẫn được giữ. Quy tắc chỉ dùng trong nhánh quét vùng của ảnh.
2. `src/safegate/vision/media_export.py` tránh gọi `cv2.resize` để tạo bản sao khi video đã đúng kích thước WebM. Hồi quy kiểm tra đúng đối tượng frame gốc đi tới writer. Tỷ lệ lấy mẫu và nội dung cảnh báo giữ nguyên.
3. `tests/test_media_camera_contract.py` kiểm tra JPEG nhiều tỷ lệ và việc phục hồi khi một khung lỗi. `tests/media_detail.test.cjs` và `tests/test_media_export_resize.py` tái hiện hai lỗi trước sửa.
4. `scripts/compare_ppe_models.py` chạy cùng danh sách validation, kiểm checksum và thứ tự lớp, xuất kết quả từng ngưỡng cùng năm lần đo độ trễ.

## Kiểm chứng API và giới hạn

API thật cổng 8765 qua `dist/check_webcam_ppe_api.py 8765` giữ kết quả 15/21 khung đầu trần qua nhánh camera, 0/21 qua nhánh video trên cùng khung cận và 8/8 khung đối chứng có mũ. Qua `dist/check_video_helmet_live.py`, cả bảy mốc video đầu đều có 0 hộp mũ giả, hai mốc sau có mũ thật. Đây là các đoạn cụ thể trên `data/raw_videos/videooo/videoplayback.mp4`, chưa phải tỷ lệ camera laptop hoặc USB. Chưa có gold độc lập có nhãn theo người để đo tỷ lệ cảnh báo thật đối với quay nghiêng, cúi đầu, thiếu sáng, che khuất, đứng xa và qua cổng nhiều người.

Chạy đầy đủ 197 kiểm thử Python, 6 JavaScript, Ruff, mypy, Bandit và hai CLI dry-run. Pytest có một cảnh báo deprecation từ Starlette TestClient. OpenCV báo cảnh báo codec VP8 nhưng bài kiểm thử vẫn đọc lại được WebM. Không gửi job Kaggle mới.

## Chạy lại và so sánh với model của người bạn

Chạy web từ thư mục dự án với `..venvScriptspython.exe scripts/run_media_web.py`. Cổng 8765 đang phục vụ bản đã sửa. Danh sách 96 ảnh trong `dist/current-ppe-audit/validation_96.txt` dùng lấy mẫu bằng `random.Random(26)` trên tên file JPG validation đã sắp xếp. Giữ nguyên danh sách và nhãn so sánh khi thêm ứng viên. Dùng kết quả độc lập có nguồn khác để kiểm chứng trước khi triển khai.

```powershell
..venvScriptspython.exe scripts/compare_ppe_models.py --dataset dist/ppe4_verified --manifest dist/current-ppe-audit/validation_96.txt --model data/kaggle_results/ppe_train_yolo26n/best.onnx cefc813b851ee5a8920051258b6afabaafd28659b64bd193440691a5e3092189 --model <file-ung-vien> <sha256> --output dist/current-ppe-audit/doi-chieu.json
```

Thu thập file model được phép chia sẻ, SHA-256, thứ tự lớp và quy tắc gán hộp, split theo nguồn, kích thước train và inference, epoch/batch/optimizer/learning rate, augmentation, phiên bản Ultralytics, cấu hình export, NMS, capture và ROI. So sánh detector trước, sau đó mới chạy mỗi model qua cùng pipeline trình duyệt/API và bộ video gán nhãn theo track. Chưa có model, cấu hình hoặc kết quả gốc của người bạn để kết luận nguyên nhân chênh lệch. Ưu tiên dữ liệu gold đầu nhỏ, góc nghiêng, ánh sáng camera thật và ca đi qua vạch trước khi tiến hành fine-tune trên Kaggle.

## Phép đo CPU trước và sau

Mỗi cột là trung bình ± độ lệch chuẩn mẫu của năm lượt. `docs/optimize/benchmark.py baseline` chạy trước sửa và `docs/optimize/benchmark.py after` chạy sau sửa, dùng tám khung sau khung làm nóng từ `videoplayback.mp4`. Hai bản cho cùng SHA-256 kết quả. Phép đo xuất WebM dùng `dist/current-ppe-audit/compare_export.py` và 24 khung đầu của cùng clip, đổi về 360 × 640 ở 24 FPS, tỷ lệ quét 4 lượt/giây, chạy cặp trước/sau xen kẽ. Cả 10 tệp xuất cho cùng SHA-256 của pixel sau giải mã.

| Phép đo | Trước | Sau |
|---|---:|---:|
| Đọc + nhận diện video | 3,86 ± 0,51 FPS | 4,03 ± 0,33 FPS |
| Nhận diện video | 262,86 ± 40,50 ms/khung | 248,72 ± 20,36 ms/khung |
| Đỉnh RSS trong phép đo video | 521,02 ± 0,34 MiB | 521,99 ± 0,80 MiB |
| Xuất WebM với model, 24 khung | 2,86 ± 0,19 giây | 2,77 ± 0,11 giây |

Mức chênh lệch nằm trong độ dao động giữa các lượt, chưa đủ để kết luận tăng tốc toàn hệ thống. Số đo RAM là đỉnh lấy mẫu trong tiến trình benchmark, không đo toàn bộ máy hay soak camera.

Đo HTTP loopback bằng `dist/current-ppe-audit/http_latency.py`, bỏ một lượt làm nóng. Năm lượt quét kỹ ảnh `005363` đạt **520,35 ± 50,96 ms/yêu cầu** và vẫn trả 4 mũ, 3 áo. Năm lượt dùng cùng bốn khung JPEG tại 0,375 / 1,5 / 3 / 5 giây của clip cho **307,31 ± 39,86 ms/yêu cầu** ở luồng video và **276,48 ± 9,32 ms/yêu cầu** ở nhánh camera API. Số đo tính từ gửi JPEG đã mã hóa đến nhận JSON, chưa gồm thời gian camera, mã hóa trong browser hay vẽ khung.
