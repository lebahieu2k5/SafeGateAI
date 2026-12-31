# Quyết định tự động

## Review cấu hình/dashboard 2026-12-18

Lịch sử dashboard đọc SQLite read-only thay vì EventStore tạo DB; lỗi DB không chặn form. Cấu hình save FileLock+revision+atomic để chống stale overwrite; YAML lỗi báo ValueError, kiểm trước nạp model. UI nhãn Việt, sơ đồ ROI, reload và export cấu hình; giữ startup-only và detector defaults, không tự đổi ngưỡng vì người dùng muốn “tối ưu nhất”. Full254 tests pass, chi tiết MONITORING_CONFIG.md. Không có performance claim khi chưa benchmark.

## Camera alert 2026-12-17

Thêm beep browser opt-in, Telegram ảnh camera opt-in qua environment + consent; không bật tự động hoặc gửi ảnh thật trong test. Track/stream/PPE cooldown300s, global30s, queue4, redacted photo SHA cache512. Không retry ambiguous HTTP timeout để hạn chế gửi trùng; dedup RAM không exactly-once/xuyên restart. Giữ ảnh crop che nửa trên trước external send, không lưu disk. Xem TELEGRAM_ALERTS.md.

## Cấu hình và backend 2026-12-17

Giữ mặc định model/ngưỡng/voter, thêm monitoring.yaml và dashboard lưu cấu hình startup (ROI rectangle/output filter, không crop). Giữ /api/status contract, dùng /api/monitoring riêng. Bỏ chữ suy luận trên UI/export theo yêu cầu nhưng giữ giới hạn heuristic trong docs và unknown trong code. ONNX đã có; TensorRT không khả dụng do không CUDA/module, thêm tool export có checksum và fail-closed thay vì đổi runtime. Chi tiết MONITORING_CONFIG.md.

## Fine-tune boots/gloves 2026-12-16

Giữ detector găng tay/ủng tách khỏi model mũ/áo; staging chuyển polygon thành box nhưng giữ nguyên dữ liệu nguồn và thứ tự boots/gloves. Kernel private version 2 đã hoàn tất, checkpoint kiểm checksum; candidate tăng mAP50–95 validation nhưng giảm recall boots nên không tự promote. Giữ seed và candidate riêng; chưa map boots sang safety-boots khi thiếu xác nhận. Chi tiết cấu hình, lỗi checksum metadata upload, kết quả và giới hạn tại [GLOVES_BOOTS_TRAINING.md](GLOVES_BOOTS_TRAINING.md).

### Logic thiếu găng/ủng tùy chọn 2026-12-17

Không train thêm lớp âm tính. Thêm adapter quan hệ dựa trên vùng pose hai bên, kiểm gán duy nhất/ambiguity và unknown; chỉ bật web bằng `--limb-ppe`, không đổi mặc định hoặc gate rules. Nhãn thiếu trên UI ghi suy luận vì vắng detection không chứng minh thiếu PPE; pose confidence không bảo đảm hết che khuất. Không dùng box người đơn thuần để báo thiếu khi tay/chân ngoài khung. Chi tiết test và giới hạn trong GLOVES_BOOTS_TRAINING.

Sửa theo ca một tay: cho phép một cổ tay đủ điều kiện tạo missing suy luận khi chưa thấy găng, nhưng một tay có găng không chứng minh cả hai tay compliant (unknown). Boots vẫn cần hai chân. Giữ nguyên confidence và voting, không tăng số lần inference. Regression trước sửa 3 fail, sau sửa full 222 tests pass.

Yêu cầu tiếp theo mở rộng cùng chính sách cho boots: một cổ chân hợp lệ có thể tạo missing khi không thấy boots; một chân mang boots và phía còn lại khuất vẫn unknown. Thay thế yêu cầu hai chân ở quyết định trước; không đổi ngưỡng/voting hoặc thêm inference. Bốn regression fail trước sửa; xem hồ sơ xác minh mới nhất tại GLOVES_BOOTS_TRAINING.

| Vấn đề | Quyết định | Lý do | Cách đổi |
|---|---|---|---|
| Dataset thiếu gold | Chặn mặc định, `--force` chỉ để kiểm thử | Không được biến train thành test | Thêm ảnh đã duyệt vào `data/inbox/gold` |
| Lớp lạ | Bỏ qua và ghi báo cáo | Không tự đoán nhãn | Thêm alias vào `configs/class_map.yaml` |
| `shoes` | Không map thành `safety-boots` | Không chứng minh giày bảo hộ | Khai báo mapping rõ ràng nếu có bằng chứng |
| Không có GPU/model | Tạo Kaggle package, local chỉ smoke | Laptop 8 GB an toàn | Đặt model/Ultralytics hợp lệ hoặc chạy Kaggle |
| Dữ liệu giả | Tách trong `data/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO` | Không lọt vào báo cáo thật | Xóa thư mục sinh ra bằng `--clean-derived` |
| BUG-007 regression fixture | Dùng ảnh JPEG hợp lệ để cô lập lỗi class ID | Fixture cũ dùng bytes không phải ảnh, đếm thêm lỗi ảnh hỏng | Không đổi production expectation; chỉ sửa fixture để test đúng một nguyên nhân |
| `test_spatial_ppe_inference` | Bổ sung hộp `head` vào fixture, giữ nguyên mọi kỳ vọng | Đặc tả yêu cầu xác nhận mũ theo head nhìn thấy. Hai test mới kiểm tra không thấy head và mũ ngoài head | Cập nhật dữ liệu và test của adapter tương ứng nếu đổi đặc tả model |
| Hai người chồng hộp | Gán mỗi detection cho một người. Ưu tiên độ phủ với head đối với mũ, sau đó xét khoảng cách đã chuẩn hóa | Tránh cùng một mũ khiến cả hai người được đánh giá đủ PPE | Thay hàm xếp hạng khi có gold set đủ ca người đứng sát nhau |
| Đơn vị tọa độ vạch | Demo nhận tọa độ tham chiếu 1920×1080, đổi x/y theo kích thước frame | Giữ cách dùng mặc định của `run_demo.py` và hợp nhất overlay với gate | Biến đổi tại đầu vào nếu ứng dụng dùng tọa độ pixel trực tiếp |
| Readiness | Phản hồi chỉ gồm `status` | Đường dẫn SQLite là thông tin nội bộ | Thêm health metadata không chứa vị trí hệ thống nếu consumer cần |
| Dataset do người dùng để sẵn | Giữ `data/raw_videos/` cục bộ và untracked | Dataset chưa xác minh mapping. Devlog yêu cầu giữ nội dung dữ liệu ngoài Git | Dùng nguồn dữ liệu được duyệt để chuẩn bị inbox theo hướng dẫn |
| Trạng thái camera/mạng | Dọn tài nguyên trên lỗi đọc và mở capture | Demo đồng bộ hiện có quy ước kết thúc ở EOF. Reconnect cần phân biệt nguồn trực tiếp và tệp | Triển khai sau khi chọn tracker và quy ước reconnect |
| Soak | Đo ngay trong tiến trình OpenCV qua Windows API sau khi xác minh PID từ launcher venv trỏ đến tiến trình trung gian | RAM/handle của launcher không đại diện cho vòng xử lý | Chạy lệnh trong báo cáo synthetic trên cùng tiến trình để tái lập |
| Đóng gói Kaggle | Gửi một `kernel.py` tự chứa danh sách tệp nguồn chỉ định và metadata private | Kaggle CLI 2.2.5 gửi nội dung `code_file` | Cập nhật allowlist nếu thêm module cần chạy ở Kaggle |
| Ngân sách phiên | Giữ số epoch cấu hình và kiểm hạn trước epoch tiếp theo, dự phòng thời gian val/export, áp thêm giới hạn qua Kaggle CLI | `time` của Ultralytics 8.4.60 thay đổi `args.epochs` trong khi train, gây khó giữ cùng lịch epoch và resume | Rà lại API trainer trước khi thay cơ chế |
| Nguồn resume | Mỗi phiên có slug riêng. Gắn output kernel cha, kiểm manifest và dùng bản `last.pt` còn optimizer | Ultralytics loại optimizer ở bước kết thúc và tiếp tục bằng checkpoint gốc | Đổi cách attach checkpoint khi tài khoản đã kiểm chứng hỗ trợ |
| Staging SH17 | Render nhãn và link ảnh trong scratch của phiên. Giữ dưới `/kaggle/working` chỉ kết quả cần tải | Tránh đưa ảnh/nhãn staged vào output | Đổi vị trí scratch nếu xác minh mount có đủ chỗ và output được kiểm soát |
| Log CLI | Chặn file log thô mặc định của `kernels output` ở CLI đã ghim. Khi có lỗi, lấy log qua stdout và che chuỗi trước khi ghi | CLI có thể tự ghi log kèm file tải về | Đổi sang cờ chính thức nếu CLI bổ sung |
| Smoke Windows | Tạo thư mục cấu hình Ultralytics và Matplotlib trước import | Lần thử đầu Ultralytics fallback sang thư mục tạm hệ thống. Lần sau log xác nhận dùng thư mục project | Chạy lại `scripts/kaggle_smoke.py` với đích mới trong dist |
| Web kiểm tra PPE | Giải mã tệp trong trình duyệt, gửi từng khung JPEG đến máy chủ chỉ bind loopback | Giới hạn RAM và giảm tải CPU trong lúc phát, tránh lưu hoặc chuyển toàn bộ tệp | Kiểm thử cùng model đã xác minh khi có artifact phù hợp |
| Cảnh báo đỏ theo người | Ảnh đánh giá từng khung, video và webcam lọc trạng thái theo phiếu thời gian | Lấy người làm đơn vị cảnh báo và giữ trạng thái mũ chưa rõ khi không thấy vùng đầu | Đo với video được duyệt và kiểm riêng các ca người đứng sát nhau |
| Model mặc định trên web | Ghi SHA-256 của bản webcam sau khi đối chiếu model trong ZIP và tệp đã giải nén | Dùng cùng model xem trước đã được người dùng chỉ định, trong phạm vi phát hiện mũ và áo | Chọn model chuẩn bằng `--model` để bật cảnh báo theo người |
| Cảnh báo PPE với model webcam | Ghép YOLO11n-pose chính thức với model hộp mũ và áo có sẵn | Mỗi cảnh báo dựa vào đầu/vai quan sát được và trang bị gán đúng người | Giữ trạng thái chưa rõ khi không đủ điểm mốc |
| Dự đoán PPE điểm thấp | Dùng vùng đầu/thân trên để gán trang bị. Dự đoán từ 5% đến dưới 25% chỉ được chấp nhận nếu hộp cùng loại khớp ở lượt 320 px với điểm tối thiểu 18%. Ngưỡng web (tối thiểu 35%) áp dụng cho hộp chưa gắn được với người. | Một thanh ngưỡng dùng chung từng vừa hiện mũ nhầm trên xe khi hạ thấp, vừa tạo cảnh báo thiếu áo khi tăng ngưỡng. Khi có dấu hiệu yếu nhưng chưa xác nhận, hiển thị trạng thái chưa rõ. | Hiệu chỉnh tiếp trên bộ ảnh độc lập có nhãn đầy đủ; không lấy riêng ảnh minh họa để đánh giá model. |

### Kiểm tra ảnh 005363

Chạy `python scripts/run_media_web.py` với model mặc định đã đối chiếu SHA-256. Gửi ảnh `005363_jpg.rf.98f044050242f49c7c7d3b45128a8a9a.jpg` trong `data/raw_videos/test/images` dưới dạng JPEG chất lượng 92 đến `POST /api/detect?confidence=...`. Đối chiếu trước và sau bằng mã `a422195` và bản sửa trên cùng ảnh.

| Ngưỡng | Trước (mũ / áo / báo thiếu áo) | Sau (mũ / áo / báo thiếu áo) |
| --- | --- | --- |
| 6% | 5 / 4 / 0 | 4 / 4 / 0 |
| 15% | 4 / 3 / 1 | 4 / 4 / 0 |
| 35% | 4 / 3 / 1 | 4 / 4 / 0 |
| 54% | 4 / 2 / 2 | 4 / 4 / 0 |

Kiểm tra bằng thao tác chọn tệp trong Chrome cho cùng kết quả tại 35% và 54%. Qua API ở 35%, ảnh `005356` và `005333` vẫn báo thiếu áo cho lần lượt 2 và 3 người. Đây là kiểm tra hồi quy trên các ảnh cụ thể.

### Kiểm tra áo chồng lấn và người ở xa

| Ảnh trong `data/raw_videos/test/images` | Lỗi trên `8092698` | Web sau sửa, chọn tệp bằng Chrome ở 35% |
| --- | --- | --- |
| `005406` | Hộp áo 26% phủ phần thân trên của hai người, một người bị báo thiếu áo. | 2 mũ, 2 áo, 0 cảnh báo. |
| `005300` | Quét toàn ảnh không tìm thấy mũ hoặc áo của công nhân cạnh bánh xe. | 1 mũ, 1 áo, 0 cảnh báo. |
| `005363` | 4 mũ, 4 áo, 0 cảnh báo. | 4 mũ, 4 áo, 0 cảnh báo. |
| `005356` và `005333` | Phát hiện người thiếu áo. | Giữ cảnh báo thiếu áo ở 2 và 3 người tương ứng. |

Chạy `python scripts/run_media_web.py --port 8767`, mở cổng này trong Chrome, chọn ảnh gốc rồi bấm **Bắt đầu nhận diện**. Với hộp áo phủ ít nhất 60% của hai vùng thân, thử lại toàn cảnh ở 768 px. Nếu vẫn thiếu bằng chứng riêng cho từng người, trả về chưa rõ. Với người có chiều ngang không quá 18% khung và có vùng cần kiểm tra, quét lại vùng người ở 256 px, giới hạn hai vùng mỗi khung. Ảnh `005300` cũng cho kết quả 1 mũ và 1 áo qua API ở JPEG chất lượng 92. Một lần mã hóa lại ở mức 84 làm mất cả hai dự đoán, nên web giữ mức 92 cho cả ảnh và khung video. Các ảnh trên dùng để kiểm tra hồi quy cục bộ. Chưa có kết quả đánh giá độ chính xác hoặc tốc độ trên bộ video độc lập cho thay đổi này.

### Ảnh cắt và quét vùng phóng to

Chạy `python scripts/run_media_web.py --port 8769`, chọn `data/raw_videos/test/images/005300(1).jpg` trong Chrome. Tệp cắt 337 × 337 từng trả về 0 mũ, 0 áo và hai cảnh báo thiếu cả hai trên `c3c682f`. Bản sửa kiểm tra ở hai kích thước khi vùng đề xuất quanh người vẫn thiếu kết quả. Nó tìm được 1 mũ và 1 áo của người cạnh xe ở mức 86%. Với người trong cabin, các vùng đầu và thân nhìn thấy quá nhỏ, nên kết quả giữ ở trạng thái chưa rõ.

Phóng đến 200%, dịch khung sang phải và xuống, rồi quét vùng đang xem. Chrome gửi khung 169 × 169 lấy từ ảnh gốc, hiển thị 1 mũ và 1 áo trong vùng. Giảm về 150% hoặc về vừa khung khôi phục kết quả toàn ảnh. Quét vùng giữ các phát hiện trong toàn ảnh nằm trọn trong vùng và bỏ trùng với các hộp mới. Ca kiểm tra hồi quy `005300`, `005406`, `005363` và `005356` giữ được số hộp và cảnh báo đã kiểm chứng trước đó.

### Kiểm tra áo trên ảnh 005387

Chạy `python scripts/run_media_web.py --port 8770` và mở ảnh `005387_jpg.rf.b2ee7c0a8f4031d309ab9a5abd50bb2b.jpg` từ `data/raw_videos/test/images` trong Chrome. Mốc 416 px thấy 6 mũ nhưng bỏ sót áo. Với ảnh tĩnh chưa có hộp áo, kiểm tra thêm ở 640 và 768 px rồi chỉ nhận hộp khớp cùng một người. Chrome hiển thị 6 mũ, 1 áo đúng người phía trước, và 5 cảnh báo thiếu áo. Hai bản cục bộ của ảnh nằm trong `test`. Phiên huấn luyện private chỉ gắn SH17 chính thức, giữ ảnh kiểm tra cục bộ.

### Hiển thị kết quả giữa các lượt quét video

Trình duyệt làm mượt vị trí các hộp khớp nhau theo chuyển động giữa hai lần suy luận. Kết quả hết hạn sau 1,6 giây phát theo thời gian thực và được xóa khi tua. Trạng thái cảnh báo vẫn đến từ model và bộ bỏ phiếu theo người. Lượt kiểm tra ảnh tĩnh ở nhiều độ phân giải không được bật khi phát video.

Chạy `node --test tests/media_motion.test.cjs` để kiểm tra chuyển động, hết hạn và phản hồi rỗng. Trên Chrome ở cổng 8770, mở `data/raw_videos/videoplayback.mp4` ở tốc độ 1×. Trong khoảng 8 giây đầu, quan sát được 19 kết quả suy luận phân biệt và kết quả được hiển thị tại 83/83 lần lấy mẫu giao diện sau phản hồi đầu tiên. Với phản hồi kiểm thử trễ 520 ms, 33/33 mẫu giữ hộp hiển thị sau lần nhận diện đầu tiên. Các số này dùng để kiểm tra hiển thị trên máy hiện tại.

### Cân bằng độ chính xác và tốc độ trên Ryzen 5 3500U

Giữ checkpoint YOLO11n đã đối chiếu SHA-256 trong `configs/media_web_model.json`. Giữ 416 px cho video, ghép người với trang bị và theo dõi bằng tracker hiện có. Cả kết luận đủ và kết luận thiếu đều cần tối thiểu 5 quan sát dùng được và tỷ lệ 60% trong cửa sổ mặc định. Trường hợp thiếu bằng chứng được ghi ở cổng với `severity=uncertain` và không phát cảnh báo. Ca che khuất của kiểm thử tích hợp trước đây mong đợi `ok`; nay mong đợi `uncertain` vì tại thời điểm qua vạch chưa có 5 lần quan sát được đầu. Số sự kiện và cảnh báo của fixture giữ nguyên.

Rà 120 ảnh JPG lấy từ `raw_videos/valid/images` bằng `Random(41).sample` trên danh sách sắp xếp. Điểm xuất phát là YOLO11n ở 416 px, NMS IoU 0,50, khớp nhãn cùng lớp một-một theo thứ tự confidence với IoU ≥ 0,50. Các hộp dự đoán chưa ghép nhưng có IoU trong [0,20; 0,50) với nhãn chưa ghép được ghi `localization`. Một hộp lệch có thể đi cùng một nhãn bị bỏ sót. Báo cáo từng lỗi nằm ở `dist/ppe-benchmark/audit-120.csv`.

| Ngưỡng | Nhãn mũ bị bỏ sót | Nhãn áo bị bỏ sót | Hộp mũ không khớp | Hộp áo không khớp | Hộp lệch vị trí (mũ / áo) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 25% | 29 | 33 | 14 | 5 | 3 / 1 |
| 35% | 33 | 33 | 10 | 3 | 2 / 1 |
| 50% | 36 | 33 | 6 | 2 | 2 / 0 |

Giữ ngưỡng web mặc định 35%. Kết quả trên đo model YOLO11n đơn lẻ, với các nhãn hiện có và không có nhãn riêng cho nguyên nhân che khuất. `scripts/evaluate_events.py` xuất thêm `tn` và `false_alarm_rate`. Tỷ lệ tính trên lượt được gán nhãn không vi phạm. Cảnh báo dư không khớp một lượt nào được tính vào `fp` cho precision, còn tỷ lệ báo sai có mẫu số xác định từ ground truth. Ô tỷ lệ để trống khi ground truth không có lượt âm tính.

Validation dùng 380 ảnh từ `raw_videos/valid`, với 669 hộp mũ và 174 hộp áo. YAML cục bộ tại `dist/ppe-benchmark/local-validation.yaml` trỏ tới `valid/images` và dùng nguyên thứ tự lớp xuất từ dataset. Với checkpoint đã xác minh, gọi `YOLO(weights).val(data=..., imgsz=..., device="cpu", batch=1, workers=0, plots=False)` ở 416, 512 và 640 px. Kết quả tổng hợp và theo lớp ghi tại `dist/ppe-benchmark/local-validation-metrics.json`. Đây là validation của bộ dữ liệu cục bộ, chưa có tập gold độc lập.

| Kích thước | Precision | Recall | mAP50 | mAP50–95 | Recall riêng áo |
| --- | ---: | ---: | ---: | ---: | ---: |
| 416 | 78,9% | 58,3% | 67,0% | 47,9% | 46,6% |
| 512 | 88,7% | 58,3% | 69,0% | 50,2% | 44,8% |
| 640 | 84,0% | 62,3% | 71,2% | 54,1% | 49,4% |

Đo tốc độ riêng bằng `python scripts/benchmark_inference.py --weights dist/ppe-benchmark/yolo11n-current.pt --source data/raw_videos/videoplayback.mp4 --imgsz 416 --threads 2 --warmup 5 --frames 45 --output dist/ppe-benchmark/416.csv`. Lặp lại cho 512 và 640. Với ONNX, dùng bản xuất từ cùng checkpoint ở 416 px, FP32, opset 17, `simplify=False`. Lệnh benchmark thay `--weights` bằng `dist/ppe-benchmark/yolo11n-current.onnx`. PyTorch 2.9.1+cpu, Ultralytics 8.4.60, ONNX 1.21.0 và ONNX Runtime 1.26.0. Cờ `--threads` áp dụng cho PyTorch. Phép đo dùng thời gian `predict` sau đọc khung hình, gồm tiền xử lý, suy luận và hậu xử lý; không gồm pose, tracking hoặc trình duyệt. RAM là RSS cao nhất lấy mẫu sau từng khung trong tiến trình benchmark.

| Backend và kích thước | FPS | Trung bình (ms) | P95 (ms) | RAM lấy mẫu (MiB) |
| --- | ---: | ---: | ---: | ---: |
| PyTorch 416 | 9,72 | 102,9 | 132,1 | 378 |
| PyTorch 512 | 7,19 | 139,1 | 184,1 | 302 |
| PyTorch 640 | 5,00 | 199,9 | 249,3 | 389 |
| ONNX Runtime 416 | 12,61 | 79,3 | 101,5 | 395 |

Giữ backend PyTorch cho web: phép thử ONNX đo riêng detector và chưa đo độ chính xác hoặc độ trễ toàn bộ luồng web/cổng sau khi đổi backend.
## Xuất kết quả theo thư mục

Trang web nhận danh sách tệp do người dùng chọn và xử lý từng tệp qua máy chủ loopback. Ảnh xuất PNG có hộp PPE và cảnh báo. Video xuất WebM không âm thanh, giữ tốc độ khung hình của nguồn, lấy mẫu nhận diện khoảng bốn lần mỗi giây và dùng cùng bộ bỏ phiếu với trình xem. Mỗi kết quả có nút tải riêng. Tệp tạm phía máy chủ được dọn sau khi gửi kết quả hoặc khi xử lý gặp lỗi. Khi rời trang, kết quả chưa tải không còn trong danh sách của phiên đó.

Khi có kết quả đầu tiên, màn hình tự hiện cặp tệp gốc và tệp đã nhận diện. Nút **So sánh** chọn cặp khác. Trình duyệt đo thời gian từng tệp từ lúc gửi đến khi nhận hết kết quả. Tốc độ trung bình bằng số tệp hoàn tất chia cho tổng thời gian các lượt xử lý thư mục, kể cả công xử lý các tệp không thành công và trừ thời gian nghỉ giữa các lượt. Đây là thời gian người dùng chờ, gồm truyền dữ liệu cục bộ và kết xuất.

### Giảm lượt quét lại không thể xác nhận PPE

Chỉ chạy lượt xác minh áo toàn cảnh khi có vùng thân trên hợp lệ để gán hộp. Với lượt quét vùng người nhỏ, chỉ chạy kích thước thứ hai khi lượt đầu tìm thấy ít nhất một ứng viên thuộc loại PPE chưa xác nhận và có vùng quan sát. Ngưỡng, checkpoint, kích thước quét và cách ra cảnh báo giữ theo cấu hình hiện tại. Thử khóa số luồng CPU ở mức 2 bị loại sau khi đo xuất ảnh qua API vì cả hai lượt thử đều chậm hơn phiên đang dùng.

Đo lại bằng `python dist/benchmark_ppe_safe.py`, dùng chung hai checkpoint đã xác minh, cùng khung BGR và confidence mặc định 35%. Luân phiên thứ tự chạy mã cũ/mới ở mỗi cặp. So sánh chính xác hộp, độ tin cậy và dữ liệu theo người. Trên 16 ảnh gốc trong `data/raw_videos/test/images`, 32 lượt so sánh khớp, trung vị lần lượt 729 ms và 704 ms. Trên ba vùng cắt của ảnh 005387 có người nhưng không có vùng thân trên, 9 lượt so sánh khớp, trung vị lần lượt 731 ms và 431 ms. Đây là thời gian nhận diện trong tiến trình, không gồm xuất PNG hay gửi kết quả. Từng lượt được ghi tại `dist/ppe-speed-parity/safe-optimization.json`.

## Chế độ quét và ngưỡng riêng cho thư mục

Mặc định **Tự động** giữ cách quét thư mục hiện tại. **Quét kỹ** tăng số vùng người ở xa có thể quét lại trên mỗi ảnh từ hai lên bốn khi dùng model pose và tăng tần suất lấy mẫu video mục tiêu từ bốn lên tám lần mỗi giây, tùy FPS nguồn. Cả hai chế độ dùng cùng các điều kiện xác nhận PPE. Với model pose, ngưỡng trong thư mục lọc các hộp chưa gán người và có mặc định 35%. Với model không dùng pose, giao diện gọi đây là ngưỡng tin cậy. Cài đặt được chụp tại đầu lượt. Sau khi đổi cài đặt, người dùng có thể yêu cầu xử lý lại cả thư mục để tránh trộn kết quả của hai cấu hình.

Tải hàng loạt dùng ZIP tạo trong trình duyệt từ các PNG và WebM đã xuất thành công. Gói giữ thư mục con, thêm hậu tố nếu tên đầu ra bị trùng và không cần chạy lại nhận diện. Định dạng ZIP dùng phương thức lưu nguyên dữ liệu vì PNG và WebM đã nén. Giới hạn dung lượng tải ZIP là 2 GB.

## Rà soát và đo lại SafeGate

- Dừng staging nếu ảnh trùng byte sẽ xuất hiện ở train và validation. Giữ ranh giới nhóm để người vận hành quyết định cách xử lý nguồn trùng. Kiểm tra trên tệp thực hiện có và trên tên đầu ra được sinh từ SHA.
- Áp dụng `min_box_area` của cấu hình hiện tại. Dung sai kiểm tra biên là 10⁻⁶ theo tọa độ chuẩn hóa, nhằm xử lý sai số khi xuất số thập phân.
- Dùng lifespan FastAPI để quản lý kết nối của API lịch sử. Giữ endpoint, dữ liệu JSON và schema SQLite. Giữ dịch vụ lịch sử trên loopback trong buổi kiểm tra.
- Giữ checkpoint, backend, ngưỡng, kích thước ảnh, kiến trúc, cách xác minh PPE và giao diện hiện tại. Không cài thêm phụ thuộc trong lượt này. Các cảnh báo thư viện được ghi để nâng cấp trong môi trường thử nghiệm riêng.

## Quét kỹ ảnh có người ở xa

Chỉ lượt quét kỹ ảnh chạy pose ở 768 px và kiểm tra lại vùng thân chưa xác định kể cả khi đã tìm được áo của người khác. Kết quả áo từ lượt kiểm tra lại phải khớp tại hai kích thước và thuộc cùng một người. Tín hiệu riêng lẻ giữ trạng thái chưa rõ. Thiết lập quét thường, camera và video giữ nguyên.

Nút `Quét kỹ toàn ảnh` chạy cùng chế độ quét ảnh ở mức thu phóng 100%. Chế độ này kiểm tra tối đa sáu vùng quanh các mũ nhỏ. Hai dự đoán pose chỉ được coi là trùng khi cả thân người và vùng đầu khớp. Vùng thân hẹp cần có sự đồng thuận giữa ảnh đầy đủ và ảnh cắt mới có thể phát cảnh báo nếu model không thấy áo. Tín hiệu áo yếu chưa được xác nhận vẫn giữ trạng thái chưa rõ. Chế độ này tiếp tục nhận diện lớp áo phản quang của checkpoint hiện tại.

Trong phần so sánh thư mục, quét vùng dùng ảnh gốc hoặc khung hình gốc của video đang tạm dừng. Yêu cầu quét dùng ngưỡng của phần thư mục và chế độ quét kỹ ảnh. Đổi tệp, đổi vùng hoặc tua video hủy kết quả đang xem. PNG và WebM tải từ danh sách vẫn lấy từ lượt xử lý thư mục đã hoàn tất. Đã kiểm thử luồng ảnh và video bằng Chrome headless với dữ liệu giả và API cục bộ.

Hiển thị vùng phóng to trong cột gốc và kết quả quét vùng trong cột kết quả. Khi phóng to video gốc, thanh tua và nút phát vẫn có sẵn dưới khung gốc. Chỉ canvas của trình xem một tệp dùng vị trí tuyệt đối.

## Chọn checkpoint YOLO26n PPE cho web cục bộ

Kaggle `run-33370` huấn luyện tiếp 12 epoch từ checkpoint YOLO26n PPE `run-95003` đã xác minh. Lượt chạy dùng 1.100 ảnh train, 380 ảnh validation, kích thước 640, batch 8, seed 42 và AdamW với LR đầu 0,0005. Tập train có 2.106 hộp mũ và 541 hộp áo. Chỉ ánh xạ hai lớp PPE. Số ảnh và số hộp của hai tập trên Kaggle khớp với bản cục bộ `thu`; chưa đối chiếu SHA-256 từng ảnh giữa hai bản vì tải bản sao Kaggle bị gián đoạn. Tập `thu/test` có 2.273 ảnh với nhãn chỉ thuộc các ID 0–7, nên không dùng để tính điểm mũ và áo.

Đối chiếu trên cùng 380 ảnh `thu/valid` bằng Ultralytics 8.4.60, PyTorch 2.9.1+cpu và ONNX Runtime 1.26.0. Dùng `YOLO.val(imgsz=640, batch=1, rect=False, conf=0.001, device="cpu")`, giới hạn vào hai lớp PPE và dùng cùng ảnh, nhãn. Lệnh chạy từ gốc dự án là `./.venv/Scripts/python.exe dist/ppe_local_validation.py` cho ba mốc và thêm đường dẫn `best.onnx` của `run-33370` để đo bản fine-tune. Kết quả từng lớp ở `dist/ppe-local-validation/*.json`. Đây là validation dùng chọn checkpoint. Chưa có bộ gold độc lập cho cảnh báo PPE.

| Checkpoint | mAP50 | mAP50–95 | Recall mũ | Recall áo |
| --- | ---: | ---: | ---: | ---: |
| YOLO11n cũ | 70,93% | 53,56% | 74,89% | 48,85% |
| YOLO26n từ `run-95003` | 68,50% | 51,04% | 76,38% | 48,28% |
| YOLO26n fine-tune `run-33370` | 68,60% | 51,84% | 76,23% | 46,55% |
| YOLO26n ONNX do người dùng cung cấp | 75,68% | 58,20% | 77,42% | 55,75% |

Web cục bộ chọn ONNX do người dùng cung cấp vì recall áo và mAP50–95 cao nhất trong các bản đã đo. Hồ sơ cục bộ `configs/media_web_model.json` ghim đường dẫn, kích thước và SHA-256 sau khi kiểm cấu trúc ONNX và lớp đầu ra. Các model nhập qua workflow Kaggle tiếp tục xác minh bằng manifest và nhật ký phiên. Bộ nhận diện đọc kích thước tĩnh 640 × 640 từ ONNX và dùng kích thước đó cho từng ảnh hoặc vùng cắt.

API cổng 8765 đã trả kết quả 3 mũ và 1 áo cho `005311`, 6 mũ và 1 áo cho `005387`, ở cả hai chế độ. Xuất PNG và WebM thành công. Ảnh `005363` có 4 mũ và chỉ 1 áo ở chế độ quét kỹ, nên vẫn là ca bỏ sót; bản fine-tune cho 4 mũ và 3 áo ở chế độ này trên riêng ảnh đó. Chưa thử webcam vật lý hoặc đo tỷ lệ cảnh báo sai với dữ liệu có đáp án.

Đã chạy `./.venv/Scripts/python.exe docs/optimize/benchmark.py after`. Do các lần đo ban đầu chạy xen với tác vụ đánh giá, đo lại xen kẽ bằng `./.venv/Scripts/python.exe dist/ppe_local_bench_paired.py`. Mỗi model có 5 tiến trình riêng. Mỗi tiến trình dùng một khung hình khởi động và tám khung hình đo trên `data/raw_videos/videooo/videoplayback.mp4`, Ryzen 5 3500U, CPU, cùng YOLO26n-Pose. Kết quả bên dưới là trung bình ± độ lệch chuẩn mẫu. Dữ liệu gốc nằm ở `dist/ppe-local-bench-paired.json`.

| Chỉ số | YOLO11n cũ | YOLO26n đang dùng |
| --- | ---: | ---: |
| Nhận diện, ms/khung | 176,1 ± 11,6 | 256,6 ± 10,7 |
| Đọc và nhận diện, FPS | 5,68 ± 0,37 | 3,89 ± 0,16 |
| RSS lớn nhất lấy mẫu, MiB | 406,73 ± 0,58 | 517,99 ± 0,50 |

Chọn bản đang dùng theo chất lượng trên validation và ca `005387`. Trên đoạn video đo, bản này xử lý chậm hơn và dùng thêm RAM. Số FPS đo là tốc độ đọc và nhận diện, chưa gồm truyền khung tới trình duyệt hay ghi video.

## Đánh giá hai lượt fine-tune từ best.pt PPE

`best.pt` được cung cấp ngày 2026-12-10 cho mAP50 75,68% và recall áo 55,75% trên cùng 380 ảnh validation, khớp với ONNX đang phục vụ cổng 8765 ở hai chỉ số này. Cả hai lượt Kaggle train 8 epoch ở 640 px, batch 8, LR đầu 0,0002. Trainer đọc 1.100 ảnh gốc từ `test-3` và thêm một lượt cho 165 ảnh có áo nhỏ. Lượt bổ sung có 377 hộp áo. 380 ảnh validation giữ nguyên cách chia. Ảnh đo cục bộ vẫn lấy từ `thu/valid`.

Phiên `run-69661` dùng trainer mặc định và chuyển 612/708 tensor. Ở checkpoint nguồn, các lớp trung gian của đầu phân loại có 80 kênh. Trainer đã dựng lại các lớp đó với 64 kênh và bật `end2end`, nên 96 tensor của hai nhánh phân loại không tương thích. Tái hiện kích thước và đếm tensor thành công trên CPU theo đúng phiên bản Ultralytics của Kaggle. Phiên `run-63893` dùng bản sao đầy đủ của mô hình đã nạp. Nhật ký xác nhận giữ 708 tensor và `end2end=False` trước khi bắt đầu train. Bộ kiểm thử cục bộ đã qua 160 test Python và 4 test JavaScript.

Đo các ONNX trên cùng 380 ảnh bằng `YOLO.val(imgsz=640, batch=1, rect=False, conf=0.001, device="cpu")`, Ultralytics 8.4.60 và ONNX Runtime 1.26.0. Chỉ đo hai lớp PPE. Recall trong bảng lấy theo điểm tối ưu F1 của phép đánh giá. File JSON gốc nằm trong `dist/ppe-local-validation`.

| Bản ONNX | mAP50 | mAP50–95 | Recall mũ | Recall áo |
| --- | ---: | ---: | ---: | ---: |
| Web đang dùng | 75,68% | 58,20% | 77,42% | 55,75% |
| Fine-tune mặc định `run-69661` | 58,84% | 44,15% | 65,92% | 39,66% |
| Fine-tune giữ đầu nhận diện `run-63893` | 74,45% | 55,83% | 77,05% | 55,99% |

Đếm hộp theo lớp tại ngưỡng cố định, ghép mỗi dự đoán với tối đa một nhãn ở IoU từ 0,50. Áo nhỏ là hộp có diện tích không quá 2,5% khung hình. 380 ảnh có 669 mũ, 174 áo và 108 áo nhỏ. Bảng đo bộ phát hiện, trước bước gắn hộp cho từng người và tạo cảnh báo của web. Chạy `./.venv/Scripts/python.exe dist/ppe_validate_fixed_threshold.py <onnx> <tên>` để đối chiếu.

| Model và ngưỡng | Mũ khớp | Áo khớp | Áo nhỏ khớp | Hộp áo dư |
| --- | ---: | ---: | ---: | ---: |
| Đang dùng, 0,35 | 534 | 99 | 47 | 30 |
| Giữ đầu nhận diện, 0,35 | 525 | 98 | 45 | 22 |
| Đang dùng, 0,25 | 552 | 101 | 47 | 43 |
| Giữ đầu nhận diện, 0,25 | 535 | 103 | 48 | 34 |

Rà soát qua đường `FrameDetector` với YOLO26n-Pose và ngưỡng 0,35 trên tám ảnh cục bộ. Trong chế độ quét kỹ, cả hai bản tìm 4 mũ và 1 áo trên ảnh `005363`, trong khi ảnh có bốn áo phản quang. Ở `005406` bản đang dùng tìm được hai áo và bản train lại chỉ tìm được một áo. Hai bản cùng tìm 6 mũ và 1 áo trên `005387`, cùng cảnh báo thiếu cả hai ở bảy người trong `005391`. Các ảnh này dùng để xem lỗi cụ thể. Chưa có bộ gold độc lập để kết luận về tỷ lệ cảnh báo sai ngoài thực tế.

Chọn tiếp tục phục vụ bản hiện hành ở cổng 8765. Bản giữ đầu nhận diện có số hộp áo dư thấp hơn ở ngưỡng kiểm tra, song chưa tăng được số áo nhỏ khớp ở 0,35 và mất một số nhận diện mũ hoặc áo ở các ca trên.

Đo tốc độ xen kẽ bằng `./.venv/Scripts/python.exe dist/ppe_seed_bench.py run-63893` trên Ryzen 5 3500U với cùng pose model và video `data/raw_videos/videooo/videoplayback.mp4`. Mỗi bản dùng 5 tiến trình riêng, mỗi lượt có một khung khởi động và tám khung đo. Kết quả là trung bình ± độ lệch chuẩn mẫu. Bản hiện tại dùng ONNX cố định 640 px. ONNX mới dùng kích thước động và được gọi theo các kích thước của đường xử lý video. Đo đọc và nhận diện, chưa gồm truyền khung lên giao diện hoặc lưu video.

| Chỉ số | Bản đang dùng | Bản giữ đầu nhận diện |
| --- | ---: | ---: |
| Nhận diện, ms/khung | 234,47 ± 14,49 | 149,02 ± 4,70 |
| Đọc và nhận diện, FPS | 4,27 ± 0,26 | 6,69 ± 0,21 |
| RSS lớn nhất lấy mẫu, MiB | 517,58 ± 0,46 | 453,96 ± 0,67 |

Số liệu gốc ở `dist/ppe-seed-bench-run-63893.json`. Ảnh so sánh quét kỹ ba ca chính ở `dist/ppe-review-run-63893.png`. Hai checkpoint của lượt chạy cuối đã được tải và xác minh tại `data/cloud_results/run-63893/safegate-results/E3`.

## Hộp mũ dương tính giả ở đầu videoplayback.mp4

YOLO26n ONNX 640 px trả một hộp mũ 22,9% trên tóc ở 1,0 giây của `data/raw_videos/videooo/videoplayback.mp4`. Lượt xác minh yêu cầu 320 px nhưng model tĩnh vẫn chạy 640 px, nên trả lại đúng tọa độ và điểm của lần đầu. Ở 1,5 giây, hộp sai đạt 38,8% và đi thẳng qua ngưỡng nhận hộp đã gắn với người. Thanh ngưỡng trên web điều khiển hộp chưa gắn người.

Trên luồng video hoặc webcam dùng ONNX tĩnh, hộp mũ dưới 70% phải được xác nhận bằng ảnh cắt quanh đầu. Hộp trong ảnh cắt phải đạt 50% và khớp vị trí. Hộp chưa xác nhận được giữ trạng thái chưa rõ để chờ quan sát tiếp. Ngưỡng 50% cũng áp dụng với mũ lấy từ ảnh cắt của người ở xa trên luồng này. Hộp mũ trên ảnh tĩnh dùng quy tắc hiện có.

Đo bằng `./.venv/Scripts/python.exe dist/check_video_helmet_api.py` trên video gốc, ngưỡng web 35%, JPEG 92%, lấy mẫu mỗi 125 ms. Trong 21 khung dưới 2,6 giây, số hộp mũ sai giảm từ 5 xuống 0. Cả hai bản đều nhận được mũ thật trên cả 58 khung lấy mẫu từ 2,75 giây. Kết quả từng khung trước và sau nằm ở `dist/video-helmet-api-8765.json` và `dist/video-helmet-api-8766.json`.

Đã khởi động lại web cổng 8765 và xác nhận lại bảy mốc ở cảnh đầu cùng hai mốc có mũ thật ở cảnh sau. Bộ kiểm thử Python đạt 164 bài. Lệnh `./.venv/Scripts/python.exe docs/optimize/benchmark.py after` đạt trung bình 309,39 ± 43,00 ms/khung qua năm lượt trên video này. Lượt đo trùng thời gian kiểm tra API cổng 8765 nên chưa dùng để kết luận chênh lệch tốc độ do bản vá.

## YOLO26n bốn lớp từ ppe_train_yolo26n

Thư mục `data/kaggle_results/ppe_train_yolo26n` cung cấp `best.pt`, `last.pt`, `best.onnx`, `args.yaml`, `data_4class.yaml` và `results.csv`. Dữ liệu nằm ở `data/video_raw/ppe_4class_clean.zip` với 4.305 ảnh train, 1.234 ảnh validation, 619 ảnh test. Mọi ảnh có tệp nhãn và CRC của ZIP hợp lệ. Đối chiếu SHA-256 của ảnh giữa ba split không tìm thấy bản trùng byte. README của bộ dữ liệu ghi rõ có thể còn thiếu nhãn hoặc có các cảnh gần giống nhau. Bộ test là dữ liệu thử nghiệm của dự án.

Phiên Kaggle `run-73354` khởi tạo từ `best.pt` bốn lớp của người dùng, đối chiếu SHA-256 hai đầu và giữ nguyên đầu phân loại. Nguồn ảnh là bản `test-4` đã có trong tài khoản riêng tư. Phiên chọn 1.800 ảnh train, ưu tiên một phần ảnh có đầu trần hoặc áo nhỏ, rồi dùng đủ 1.234 ảnh validation. Tập test chỉ chấm cục bộ. Cấu hình thử nghiệm dùng 640 px, batch 8, tối đa 6 epoch và AdamW với LR đầu 0,0001.

Luồng bốn lớp xử lý một lượt PPE và một lượt pose mỗi khung. `no_helmet` và `no_vest` phải khớp với vùng cơ thể của đúng một người để tạo cảnh báo. Hai tín hiệu trái nhau hoặc thiếu bằng chứng được giữ ở trạng thái chưa rõ. Quét ảnh thường dùng 640 px, quét kỹ yêu cầu 768 px và video yêu cầu 416 px. ONNX cố định luôn dùng kích thước thật của tệp. Luồng dùng trọng số hai lớp vẫn gọi quy trình kiểm tra vùng đầu có từ bản vá video.

Kaggle hoàn tất đủ 6 epoch. Nhật ký ghi `Preserved seed head: 708 tensors, end2end=False`. Kết quả và checksum tại `data/cloud_results/run-73354/safegate-results`. Chấm cả hai ONNX bốn lớp ở 640 px, batch 1, CPU và `conf=0.001` trên cùng 619 ảnh test bằng `dist/ppe4_eval.py`.

| Chỉ số test | Bản bốn lớp gốc | Bản fine-tune |
| --- | ---: | ---: |
| mAP50 | 86,60% | 85,88% |
| mAP50–95 | 51,00% | 50,34% |
| Precision | 87,43% | 83,91% |
| Recall | 80,23% | 81,33% |
| Recall đầu trần | 72,09% | 73,06% |

Trên cùng 619 ảnh, khi chỉ chấm hai lớp có mũ/có áo, mAP50 của model hai lớp cũ là 77,66%. Trung bình AP50 của hai lớp này lần lượt là 90,92% cho bản bốn lớp gốc và 90,63% cho bản fine-tune. Các số cục bộ nằm ở `dist/ppe4_verified/metrics_*.json` và `dist/ppe4-positive-active/metrics.json`.

Trong quét kỹ ảnh `005363`, bản hai lớp, bản bốn lớp gốc và bản fine-tune tìm được lần lượt 1, 3 và 4 áo. Cả hai bản bốn lớp vẫn bỏ sót PPE trên ảnh người đứng xa cạnh xe `005300`. Trên một chuỗi nhảy mốc video, cảnh báo thiếu mũ cũ có thể trùng với bằng chứng có mũ ở khung mới. Bộ bỏ phiếu nay giữ trạng thái chưa rõ trong lúc hai tín hiệu còn mâu thuẫn.

Trên `videoplayback.mp4` tại ngưỡng web 35%, lấy mẫu JPEG 92% mỗi 125 ms. Cả các bản bốn lớp đều có 0 hộp mũ ở 21 khung trước 2,6 giây và vẫn thấy mũ thật ở 58/58 khung cảnh sau. Bản bốn lớp gốc xác nhận thiếu mũ ở 14/21 khung cảnh đầu sau bỏ phiếu, so với 9/21 của bản hai lớp. Bản fine-tune xác nhận được 6/21 ở 416 px, 8/21 ở 512 px và 9/21 ở 640 px. Bản gốc xuất động thử nghiệm ở 416 px xác nhận 11/21. Các cấu hình vừa nêu giữ chung model pose và cùng quy tắc gắn PPE.

Đo CPU bằng `./.venv/Scripts/python.exe dist/ppe4_bench.py <tên> <onnx> [imgsz]`. Mỗi bản chạy 5 lượt trên tám khung đã đọc từ cả hai cảnh của cùng video, có một khung làm nóng. Bản hai lớp đạt 3,15 ± 0,18 FPS. Bản bốn lớp gốc đạt 3,74 ± 0,13 FPS trong lượt đối chiếu tuần tự với bản cũ. Ở loạt đo riêng sau khi các lượt chấm ảnh đã dừng, bản gốc đạt 4,09 ± 0,14 FPS và bản fine-tune đạt 5,10 ± 0,42 FPS ở 512 px hoặc 4,20 ± 0,22 FPS ở 640 px. Các số là trung bình ± độ lệch chuẩn mẫu và chỉ tính nhận diện.

Web cổng 8765 chọn `data/kaggle_results/ppe_train_yolo26n/best.onnx` theo điểm test và độ ổn định báo thiếu mũ trong cảnh đầu. Bản fine-tune và hai tệp trọng số được giữ ở thư mục kết quả Kaggle. Kiểm tra API ảnh, video và xuất tệp đi cùng 172 bài kiểm thử Python, 4 bài JavaScript, Ruff và mypy.

## Xác minh thiếu mũ qua webcam

Trên luồng camera bốn lớp, model có thể bỏ qua `no_helmet` khi quét cả khung dù pose thấy vùng đầu. Browser đánh dấu yêu cầu camera riêng. Khi kết quả mũ chưa rõ và vùng đầu đủ lớn, nằm trong khung, SafeGate quét thêm tối đa một ảnh cắt vùng đầu mỗi khung. `no_helmet` trong ảnh cắt cần đạt 45%, khớp vùng đầu và đủ điều kiện bỏ phiếu theo thời gian. Trạng thái vẫn chưa rõ nếu có tín hiệu mũ mâu thuẫn, vùng đầu bị cắt hoặc hai vùng đầu chồng nhau. API ảnh và video từ tệp dùng đường nhận diện trước đó.

Chạy `./.venv/Scripts/python.exe dist/check_webcam_ppe_api.py 8765` trên các khung lấy từ `data/raw_videos/videooo/videoplayback.mp4`, JPEG 92%, ngưỡng 35%. Khung đầu trần được cắt giả lập góc nhìn cận mặt. Cảnh báo sau bỏ phiếu tăng từ 0 lên 15 trong 21 khung. Mũ thật xuất hiện trong 8/8 khung có mũ. Kết quả này kiểm tra luồng API, cần thử riêng khi dùng webcam vật lý.

## Rà soát PPE bốn lớp ngày 10/12/2026

Giữ ONNX YOLO26n 640 và các ngưỡng đang triển khai sau khi đo trên 619 ảnh. Sửa ghép ID một đối một, giữ trạng thái chưa rõ khi PPE có thể thuộc nhiều người và yêu cầu bằng chứng nhất quán tại khung vượt vạch. Thêm nhật ký theo khung khi bật `--debug-ppe`. Xem [phương pháp và kết quả rà soát](review/PPE_REVIEW_2026-12-10.md).

## Webcam cận cảnh ngày 11/12/2026

Giữ một lượt quét xác minh mỗi khung. Cho phép cắt phần đệm vượt mép và gắn dự đoán thiếu mũ ở phần trên của hộp đầu nếu vị trí và độ phủ phù hợp. Chỉ giữ vùng đầu suy ra sát mép khi thấy đủ mốc mặt và hộp người nằm cách mép. Webcam có thể kiểm tra thêm phần ngực nhìn thấy khi khuất hông. Giữ yêu cầu bằng chứng từ model và bỏ phiếu. Khung xem trước dùng tỷ lệ nguồn và dành thêm chiều cao cho webcam.

Lệnh `./.venv/Scripts/python.exe dist/review_close_camera.py` so sánh API cổng 8765 và 8766 trên JPEG 92% lấy từ video đã dùng trong báo cáo. Trong tám khung cắt giả lập đầu trần sát mép, số khung xác nhận thiếu mũ tăng từ 0 lên 3, số khung xác nhận thiếu áo giữ ở 4, và cả hai bản đều giữ mũ thật trong tám khung cận cảnh đối chứng. Chuỗi 8 khung ngắn bao gồm giai đoạn tích phiếu. Webcam vật lý còn cần nghiệm thu. Dữ liệu chi tiết nằm trong `dist/ppe_close_camera_comparison.json`.

Chạy `./.venv/Scripts/python.exe docs/optimize/benchmark.py after` trên năm tiến trình độc lập, mỗi lượt đo tám khung đầu sau một khung làm nóng của `data/raw_videos/videooo/videoplayback.mp4`. Đường video từ tệp đạt 3,87 ± 0,36 FPS và 258,84 ± 25,41 ms suy luận mỗi khung. Đỉnh RAM lấy mẫu 521,46 ± 0,37 MiB. Mã băm đầu ra trùng lượt rà soát trước. Phép đo này dùng video từ tệp, còn lượt quét xác minh mới thuộc chế độ webcam.

## Audit bổ sung ảnh tĩnh và hiệu năng xuất video

Giữ camera realtime, model và ngưỡng. Chặn việc hộp PPE cũ mâu thuẫn với cảnh báo cùng vùng ở lượt quét chi tiết ảnh và bỏ resize đồng kích thước khi xuất video. Dùng bộ 96 ảnh validation cố định để đối chiếu PT/ONNX. ROI thử trên ảnh khó chưa tăng nhận diện ở hai ca ưu tiên, nên chưa triển khai thêm suy luận. [Audit bổ sung](review/PPE_AUDIT_FOLLOWUP.md)

## Đồng bộ nhận diện realtime theo mốc video

Lấy mẫu theo khung do trình duyệt báo, giữ một yêu cầu đang chạy, chặn phản hồi trùng/sai phiên và giới hạn tuổi lớp phủ. Video ngắn có chế độ quét trước và tra kết quả theo vị trí phát. Giữ 5 quan sát hợp lệ, giới hạn tuổi bằng chứng cho video, kiểm phép chạy PPE/Pose song song trước khi bật tùy chọn ở cổng 8765. [Báo cáo và benchmark](review/REALTIME_OPTIMIZATION_REPORT.md)

## Bản công khai trên GitHub

Bản công khai tách lịch sử phát triển cục bộ khỏi mã phân phối. Thông tin tài khoản riêng được thay bằng `example-owner` trong cấu hình nguồn dữ liệu Kaggle và fixture tương ứng tại `tests/test_violation_photos.py`. Điều kiện kiểm tra nguồn dữ liệu giữ nguyên. Mục `owner` của cấu hình Kaggle để trống. Bản ghi âm, tập dữ liệu, checkpoint, báo cáo cá nhân và nhật ký sự kiện giữ trên máy phát triển.

## Khoảng chờ gửi ảnh Telegram

Đặt khoảng chờ gửi lại ảnh cho cùng vi phạm là 180 giây và khoảng cách giữa các cảnh báo trên cùng máy chủ web là 10 giây. Kiểm thử dùng đồng hồ giả để xác nhận giới hạn áp dụng đúng trước và tại hai mốc, với cả trường hợp đổi người và đổi tổ hợp PPE thiếu. [Quy tắc gửi ảnh](TELEGRAM_ALERTS.md)

## Tải cấu hình giám sát khi tải lại trang

Trang nhận diện đọc lại tệp cấu hình qua `/api/monitoring`. Máy chủ cập nhật ngưỡng và bộ lọc giữa các lượt suy luận, đồng thời dùng thiết lập mới để tổng hợp quan sát cho camera. Nếu cấu hình lỗi hoặc web đang xuất tệp, máy chủ trả cấu hình đang dùng cùng thông báo. [Cách áp dụng cấu hình](MONITORING_CONFIG.md)
