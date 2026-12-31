# Cấu hình giám sát và backend — 2026-12-17

## Áp dụng cấu hình bằng cách tải lại trang

Bấm **Lưu cấu hình** trong Dashboard rồi tải lại trang nhận diện để cập nhật ngưỡng, nhãn và viền ROI. Máy chủ đọc lại tệp `--config` khi trang gọi `/api/monitoring`. Cấu hình áp dụng chung cho tiến trình web, nên tải lại các tab nhận diện đang mở để đồng bộ viền. Web giữ cấu hình hợp lệ trước đó và báo ngay trên trang nếu đọc tệp lỗi. Khi đang xuất một tệp, web giữ nguyên cấu hình cho tới khi xuất xong. Tải lại trang sau khi xuất để áp dụng thay đổi.

## Review bổ sung 2026-12-18

Ở phiên bản ngày 18/12, web đọc cấu hình khi khởi động. Cơ chế này đã được cập nhật như mô tả ở trên. Các điểm rà soát gồm:

1. Dashboard trước mở EventStore có thể tạo DB khi gõ sai path, và lỗi DB ngắt cả trang. Nay `storage/history.py:read_history` mở SQLite `mode=ro`, timeout2s, LIMIT<=1000, đóng bằng context closing, không tạo schema/DB. Lỗi lịch sử được báo riêng, cấu hình vẫn hoạt động. WAL của DB đang hoạt động vẫn theo cơ chế SQLite, không dùng immutable snapshot gây bỏ qua WAL.
2. `settings.load_settings` chuyển YAML syntax error thành ValueError dễ hiểu; CLI kiểm cấu hình trước nạp model, kể cả no-model. Cấu hình lỗi không bị âm thầm coi đã áp dụng defaults.
3. `settings.save_settings` dùng FileLock timeout2s + revision SHA-256 so với bản phiên dashboard đã mở, rồi ghi atomic. Phiên cũ không thể âm thầm overwrite bản mới từ dashboard khác. Sửa tay bằng editor ngoài lock chưa có transactional guarantee; hãy đóng dashboard form khi sửa file thủ công. Nút **Nạp lại cấu hình từ đĩa** reset widget/revision, không tự đổi server đang chạy.
4. UI thêm nhãn tiếng Việt, giải thích ngưỡng evidence khác slider hộp chưa gắn người, warning khi bỏ hết nhãn, sơ đồ ROI 640x360 và tải JSON cấu hình. ROI preview không phải frame camera/vẽ chuột; không đổi tọa độ model. Form chỉ gửi thay đổi khi bấm lưu; preview theo trạng thái đã submit.
5. Lịch sử thêm lọc `ok`, giới hạn 200/500/1000, nút làm mới. Không cache nối DB và không giữ connection qua rerun. Chỉ thống kê tập bản ghi đang hiển thị, không phải tổng toàn hệ thống hoặc lịch sử webcam media.

Bốn regression fail trước fix, sau thêm dashboard error-isolation test: full **254 Python pass** (warning Starlette cũ); mypy **57 files pass**, Bandit settings/history/dashboard không issue. Số liệu này thuộc lượt rà soát ngày 18/12. ROI vẫn là hình chữ nhật và khi quét vùng phóng to sẽ tính theo khung yêu cầu.

## Mặc định và cách chạy

Web dùng `configs/monitoring.yaml` mặc định. Chạy từ thư mục gốc:

```powershell
.\.venv\Scripts\python.exe scripts/run_media_web.py --limb-ppe --port 8766 --config configs/monitoring.yaml
.\.venv\Scripts\streamlit.exe run dashboard.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Dashboard mở local (mặc định 8501), gồm lịch sử SQLite, biểu đồ severity, tải JSON và form cấu hình. Lịch sử lấy từ demo qua cổng. Dashboard chỉ đọc SQLite và chạy trên loopback. Biểu mẫu lưu vào `configs/monitoring.yaml`, trang nhận diện nạp cấu hình khi tải lại.

## Tham số thực thi

- `positive_confidence=0.35`: bằng chứng dương model PPE bốn lớp ghép người; `negative_confidence=0.50`: bằng chứng âm. Camera crop mũ giữ offset -0.05, dương crop vẫn floor 0.50 như cũ. Model legacy không bốn lớp vẫn dùng logic cũ, không hứa hai ngưỡng này áp dụng cho mọi model.
- `limb_confidence=0.35`: găng/ủng; ứng viên yếu vẫn giữ unknown, không đổi thành thiếu khi chỉ nâng ngưỡng.
- Ba ngưỡng nhận [0.25,0.95], reject NaN/bool/ngoài phạm vi. Ngưỡng thấp tăng nguy cơ false positive; không có accuracy acceptance mới cho giá trị tùy chỉnh.
- `monitored`: subset không trùng của hardhat, safety-vest, gloves, boots; danh sách rỗng tắt output giám sát. Bộ lọc API/ảnh/video xuất, không chỉ checkbox. Không tự bật model limb khi thiếu cờ --limb-ppe.
- `roi=[x1,y1,x2,y2]`: hình chữ nhật chuẩn hóa 0–1. Người được giám sát theo bottom-center; hộp PPE theo tâm hộp. Inference toàn ảnh và association giữ nguyên, ROI chỉ lọc output, không crop/tăng tốc. Khi zoom/scan crop, ROI áp trên khung yêu cầu đó (không phải hệ tọa độ ảnh gốc toàn cảnh); dùng full-frame nếu cần ROI vật lý cố định.
- `/api/monitoring` đọc lại tệp cấu hình và trả cấu hình đang áp dụng. `/api/status` giữ định dạng hiện tại. Khi cấu hình thay đổi, web bắt đầu lại việc tổng hợp quan sát để cảnh báo theo thiết lập mới.
- Khi ROI nhỏ hơn toàn khung, bản xem trước camera vẽ viền xanh cho vùng đang giám sát và làm tối phần bên ngoài. Khung cảnh báo vẫn ôm vùng nhận diện của người nếu tâm cạnh dưới của hộp người nằm trong ROI. Phần đánh dấu dùng riêng cho bản xem trước.
- Bỏ suffix “(suy luận)”/“(suy luan)” trên web và export theo yêu cầu. Không đổi bản chất heuristic thiếu detection hoặc bỏ unknown/voting. Docs giữ giới hạn kỹ thuật, không biến missing thành kết luận chắc chắn thiếu PPE.

## ONNX và TensorRT

- PPE mũ/áo hiện dùng ONNX 640, găng/ủng candidate ONNX 512 đã xuất và smoke/parity 16 ảnh: xem GLOVES_BOOTS_TRAINING.md. Không xuất lại/thay serving artifacts không cần thiết. Pose vẫn PT, chưa benchmark đổi pose backend.
- Kiểm máy hiện tại: `torch.cuda.is_available() == False`, không module tensorrt; ORT providers Azure/CPU. **Không tạo TensorRT engine trên máy này** và không tuyên bố tăng tốc. TensorRT cần NVIDIA GPU/runtime tương thích, engine thường gắn với môi trường thiết bị build.
- `scripts/export_verified_model.py` kiểm SHA nguồn trong project, output là thư mục mới dưới dist, không overwrite; hỗ trợ `--format onnx` (opset17/static/FP32) hoặc `--format engine` (CUDA0/FP32/workspace1GiB). Không autoinstall, không tự dùng engine trong sản phẩm. Chỉ source tin cậy vì PT deserialize có rủi ro; ghim checksum/ledger trước load. Chạy export dưới giới hạn công việc 30 phút của project, đặc biệt build TensorRT cần giám sát thời gian ngoài tiến trình nếu chạy trên GPU khác.
- Đã chạy thử engine export với checkpoint checksum đúng: tool dừng trước tạo output vì thiếu CUDA/TensorRT. Không cài package, không train, không đổi backend. Bản .engine chưa được build/test; cần GPU thật, kiểm output parity/gold và benchmark >=5 lượt trước promotion.

## Kiểm chứng

Test cấu hình: schema/bounds, ROI không crop input, nhãn output, weak limb evidence, dashboard AppTest dùng EventStore giả để không ghi DB thật. Hồi quy phát hiện thay đổi contract status; sửa bằng endpoint monitoring riêng, giữ test cũ.

Thay ROI hoặc nhãn chỉ thay đổi cách lọc kết quả. Mô hình vẫn nhận toàn bộ khung hình đầu vào.

Kết quả kiểm cuối: full pytest **239 pass**, một warning Starlette cũ; Node **14 pass**; Ruff pass; mypy src/scripts **55 files pass**; Bandit settings/export/dashboard không báo issue. Dashboard AppTest nằm trong suite. Engine export exit lỗi có chủ đích trước ghi output vì môi trường không hỗ trợ.
