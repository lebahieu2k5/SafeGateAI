# Hạng mục bị chặn hoặc chưa đạt

## Backend và cấu hình giám sát 2026-12-17

Đã thêm cấu hình startup ngưỡng/ROI/nhãn và dashboard chỉnh cấu hình, bỏ suffix suy luận trên UI/export (logic unknown/voting giữ nguyên). Máy không có CUDA/TensorRT; engine export bị chặn có kiểm soát, chưa có .engine hoặc benchmark tăng tốc. ONNX detectors giữ nguyên. Xem [MONITORING_CONFIG.md](MONITORING_CONFIG.md).

## Găng tay và ủng — 2026-12-16

Kernel private `example-owner/safegate-gloves-boots-20261216` version 2 đã COMPLETE; checkpoint tải về và kiểm checksum. Validation mAP50–95 tăng từ 41,18% lên 42,95%, nhưng recall boots giảm từ 95,72% xuống 94,79%; giữ ứng viên riêng, không tự promote. Dataset chỉ có train/valid, không có test/gold độc lập; nhãn boots chưa xác nhận là safety-boots. Website nguồn trả 403 khi kiểm license; CC BY 4.0 lấy từ YAML đi kèm. Xem [quy trình và bằng chứng](GLOVES_BOOTS_TRAINING.md). Không thay model mũ/áo hoặc tích hợp cảnh báo thiếu găng/ủng trong lượt này.

| Phạm vi | Bằng chứng | Điều kiện hoàn tất |
|---|---|---|
| Dữ liệu, model, mAP và FPS thật | `docs/review/environment.md` và `docs/STATUS.md`. Inbox đang có tệp cấu hình. Có dataset cục bộ ở `data/raw_videos/` ngoài inbox. | Duyệt nguồn và mapping của bộ dữ liệu cục bộ hoặc SH17, chuẩn bị gold độc lập, chạy huấn luyện GPU và kiểm chứng model. |
| API dùng thực tế | BUG-024. `/events` trả kết quả không token. Compose giới hạn cổng máy chủ về loopback sau BUG-030. | Chốt auth, role và giới hạn login trước khi triển khai. |
| Snapshot và quyền riêng tư | `run_demo.py --save-violations` đã lưu ảnh cắt có che phần đầu trong kiểm thử mô phỏng. Trình xem mũ/áo vẫn chạy riêng. | Nhập model có hồ sơ hợp lệ để nghiệm thu camera thật. Cơ chế lưu hiện giới hạn số ảnh, thời hạn lưu do người vận hành quản lý. |
| Cảnh báo thiếu PPE trên web và webcam | Bản mặc định ghép YOLO26n PPE bốn lớp với YOLO26n Pose. Cảnh báo thiếu trên luồng này cần bằng chứng âm tính gắn với vùng quan sát được. | Đo trên camera thật, với nhãn theo người cho cảnh đông, che khuất và thiếu sáng. [Audit bổ sung](review/PPE_AUDIT_FOLLOWUP.md) |
| Độ tin cậy camera và nhiều người | BUG-027. Camera offline kết thúc phiên. Centroid tracker chưa được thay bằng ByteTrack/BoT-SORT. | Kiểm thử camera thật, ID switch, FPS khác nhau, tái vào nhiều lượt và mất/nối lại camera. |
| Pipeline dữ liệu A–H | BUG-026, BUG-028, BUG-029. Synthetic chạy A/B/D/E (tạo package)/H. C/F/G, license gate, pHash, COCO/VOC, một phần ca YOLO, khóa lần chạy và ghi state nguyên tử còn thiếu. | Chốt schema và metadata để triển khai C/F/G, giữ gold độc lập và kiểm chứng resume/đồng thời. |
| Kiểm thử vàng và soak | `docs/REVIEW_COVERAGE.md` và `docs/review/results.md`. Test vàng xác minh event và cảnh báo SQLite. Phần ảnh bằng chứng, ID switch và reconnect còn thiếu. | Bổ sung các ca chưa có adapter. Chạy soak dài với camera và model được duyệt. |
| Ngưỡng và kết thúc review | `docs/review/results.md` và `docs/review/mutation.md`. Chưa có hai lượt liên tiếp không phát hiện High/Critical. Các báo cáo ghi phạm vi đã thực hiện. | Hoàn tất các ca còn thiếu và xác nhận lại tiêu chí. |
| Kaggle GPU và checkpoint chain | CLI đã cài. Chưa có owner hoặc cơ chế đăng nhập Kaggle trên máy. Đẩy kernel, quota, attach SH17, internet phiên GPU và nối checkpoint chưa kiểm chứng trên tài khoản thật. | Điền owner, đăng nhập, bật quyền và kiểm tra điều khoản SH17. Thực hiện smoke Kaggle trước E1/E2. Xem `docs/KAGGLE_TRAINING.md`. |
| Đánh giá gold và tích hợp model | Không có ảnh gold thật. Demo còn thiếu ghi snapshot riêng tư trong đường đi bình thường. Importer báo điểm val riêng, chặn tích hợp nếu chưa đánh giá gold hoặc chưa qua nghiệm thu demo. | Chuẩn bị gold và video có đáp án, nối snapshot riêng tư rồi hoàn tất nghiệm thu ứng viên trước khi thay trọng số đang dùng. |
| Nguồn ảnh `005363` và nhãn PPE | Hai bản tìm thấy nằm trong nhánh `test` của `data/raw_videos`, cùng bốn dòng có ID `5`, tên lớp tương ứng trong YAML cũng là `5`. Model mặc định ghi đường dẫn YAML trong Kaggle, chưa có manifest từ phiên tải thủ công để xác minh ảnh nào thuộc `train`. | Nếu huấn luyện lại, đối chiếu nguồn ảnh, tên lớp và chú thích mũ/áo rồi chọn tập đánh giá độc lập trước khi gửi phiên GPU. |
| Áo của người ngồi trong cabin trong `005300(1).jpg` | Kết quả Auto Label là dự đoán tham chiếu. Vùng thân nhìn thấy trong bản cắt nhỏ và có vật chắn, model đang dùng chưa xác nhận được áo. | Đối chiếu ảnh rõ hơn hoặc nhãn do người kiểm tra xác nhận để đánh giá cải thiện model cho trường hợp che khuất. |
| Đánh giá độc lập và dữ liệu khó | Trong bản cục bộ `raw_videos`, `train` và `valid` dùng ID 8 và 9 cho mũ/áo, còn `test` chỉ có ID 0–7. Kiểm tra SHA-256 không thấy ảnh JPG trùng byte giữa các tập. `inbox` chưa có ảnh gold hoặc video qua cổng được gán đáp án. | Đối chiếu lại ID và gán các hộp PPE còn thiếu. Ưu tiên áo bị che, người đứng sát hoặc quay ngang, và áo thường dễ nhầm. Giữ mỗi video/phiên camera trong một tập để tránh cùng cảnh xuất hiện ở train và gold. Chưa báo cáo tỷ lệ báo sai thực tế khi thiếu nhãn sự kiện. |

## Nghiệm thu realtime theo mốc video

Đã đo Chrome và HTTP trên clip cục bộ. Còn thiếu webcam vật lý, video khó gán nhãn theo người, đánh giá đổi ID và thử quét trước từng đoạn với tệp dài. [Phạm vi kiểm chứng](review/REALTIME_OPTIMIZATION_REPORT.md)

## Nghiệm thu YOLO26n bốn lớp

Tập test 619 ảnh và luồng API webcam mô phỏng đã được đo. Cần video qua vạch cùng nhãn theo người và phiên camera độc lập để đo bỏ sót và cảnh báo sai ngoài thực địa. Chưa nghiệm thu webcam vật lý. Xem [báo cáo rà soát PPE](review/PPE_REVIEW_2026-12-10.md).

## Kết quả còn thiếu trên phase/optimize

- Camera thật, notebook Kaggle/Colab và Docker build chưa được nghiệm thu lại. Đã chạy suy luận CPU trên video cục bộ, thiếu nhãn gold độc lập để xác minh độ chính xác.
- Kiểm tra trong lượt đầu tìm thêm hai lỗi High. Hai lượt sau có phạm vi hẹp hơn. Chưa đủ bằng chứng cho hai lượt liên tiếp rà soát toàn bộ mà không phát hiện High/Critical mới.
- Đã đo bước đọc, toàn khối nhận diện và thời gian tiền xử lý, suy luận, hậu xử lý của predictor trên video. Chưa đo đường đi A–H hoàn chỉnh vì các bước C/F/G chưa có đường chạy đầy đủ.
- Audit môi trường báo 13 mục trên hai gói Torch và ONNX, tương ứng 11 mã duy nhất. Giữ phiên bản hiện dùng trong vòng này vì bản vá chưa qua kiểm tra tương thích checkpoint và suy luận CPU. Kết quả gốc ở `dist/opt-audit.json`.
- Xác thực, quyền truy cập, làm mờ và khôi phục camera vẫn cần nghiệm thu riêng trước khi triển khai cho người dùng ngoài máy.
