# Tối ưu nhận diện video theo thời gian thực

## Phạm vi và nguyên nhân

Máy đo là AMD Ryzen 5 3500U, 4 nhân / 8 luồng, Windows. Video thử là `data/raw_videos/videooo/videoplayback.mp4` (24 FPS), cùng YOLO26n ONNX và YOLO26n Pose đã kiểm checksum theo cấu hình dự án. Ngưỡng model, ánh xạ lớp và dữ liệu được giữ trong suốt phép đối chiếu.

- Bản cũ đã có luồng phát dùng `requestVideoFrameCallback` để vẽ và mỗi tab chỉ có một yêu cầu inference đang chạy. Video từ tệp vẫn chờ **75 ms** sau mỗi phản hồi rồi mới lấy mẫu tiếp. Khi tốc độ phát tăng, đối tượng đi xa hơn giữa hai lần lấy mẫu và một người có thể rời khung trước khi đủ năm quan sát.
- Bản cũ lấy `video.currentTime` từ bộ hẹn giờ. Thời điểm của khung vừa được trình duyệt trình chiếu có thể khác thời điểm lấy từ đồng hồ phát. Trần tuổi lớp phủ cũng tăng cùng tốc độ phát, lên đến 3,2 giây theo thời gian video ở 2×.
- Đường xuất WebM giải mã bằng OpenCV, lấy mẫu theo vị trí cố định của video, rồi ghi khung đã vẽ theo thứ tự. Thời gian đợi inference ảnh hưởng thời gian xuất file, còn khoảng cách giữa hai mẫu trong video không phụ thuộc phần cứng. Hai đường dùng chung bộ nhận diện, pose và quy tắc ghép PPE. Camera còn có lượt xác minh ROI khi cần.
- Phép đo HTTP với bản cũ cho khoảng 2,88 lượt/s ở 1× và 3,11 lượt/s ở 2×. Ở 2×, không có cảnh báo thiếu PPE trong năm lượt đo ngắn. Nếu mọi mẫu đều hợp lệ, khoảng từ lần lấy mẫu đầu đến lần lấy mẫu thứ năm gần `4 / FPS AI`. Độ trễ phản hồi của lần quét cuối phải cộng riêng. Ở 5 FPS, hai lần lấy mẫu cách 0,2 giây, nên cần khoảng 0,8 giây từ mẫu đầu đến mẫu thứ năm.

## Kiến trúc đã triển khai

```mermaid
flowchart LR
  A[Video hoặc camera] --> B[Trình duyệt phát và báo mốc khung hình]
  B --> C[Vẽ theo thời điểm trình chiếu]
  B --> D[Lấy khung mới khi inference rảnh]
  D --> E[Một yêu cầu JPEG có mã khung và mã phiên]
  E --> F[YOLO26n ONNX và Pose]
  F --> G[Ghép theo người và bỏ phiếu]
  G --> H[Kiểm tra phiên, mốc và tuổi khung]
  H --> C
  I[Tệp video ngắn] --> J[Quét trước bằng bộ xử lý video offline]
  J --> K[Bảng kết quả theo mốc giải mã]
  K --> C
```

- Khi chạy, web lấy mẫu trong callback khung mới. Một request ở trạng thái đang xử lý đồng nghĩa với việc bỏ qua các khung đến trong thời gian đó, không đẩy ảnh vào hàng đợi. Dùng `requestAnimationFrame` và bộ đếm khung nếu trình duyệt không hỗ trợ callback video. Vẫn lùi 500 ms khi server đang bận.
- Mỗi yêu cầu luồng video/camera có `stream_id`, `timestamp` của video, `frame_id` tăng dần và `capture_timestamp` tính bằng đồng hồ đơn điệu của browser. Server trả lại bộ nhận dạng, từ chối mã khung hoặc timestamp trùng và đến muộn trước khi chạy model. Tua, chuyển nguồn và dừng nhận diện đặt lại phiên, đồng thời hủy request cũ ở trình duyệt. Khung nặng đã vào ONNX có thể vẫn chạy hết trong server.
- Trần tuổi lớp phủ với video từ tệp là **0,90 giây theo video** hoặc trần cũ theo tốc độ nếu ngắn hơn. Camera giữ trần cũ 1,6 giây ở 1×. Vị trí ước lượng giữa hai kết quả chỉ được dùng khi vẽ. Chế độ hiệu năng tách các hộp ước lượng khỏi hộp từ model.
- Bỏ phiếu video lấy tối đa 15 quan sát gần nhất và chỉ giữ bằng chứng trong **3 giây theo video**, áp dụng cho quét trực tiếp, quét trước và xuất video. Điều kiện tối thiểu vẫn là **5 quan sát hợp lệ**, tỷ lệ đồng thuận 60%. Camera trực tiếp và demo cổng giữ cửa sổ cũ. Một track mất quan sát hoặc có bằng chứng mâu thuẫn vẫn có thể trở về UNKNOWN, và vạch ảo dùng thêm xác nhận ở khung hiện tại.
- **Quét trước để phát đồng bộ** là chế độ tùy chọn cho video tối đa **60 giây**, kết quả JSON giới hạn **8 MiB**. Server quét cả đoạn ngắn theo chính sách xuất video 4 mẫu/giây mặc định, dùng mốc giải mã đã chuẩn hóa về điểm bắt đầu khi có mốc phù hợp. Trình duyệt tra kết quả tại vị trí đang phát hoặc đang tua, kể cả ở 2×. Tệp nguồn vẫn được phát với âm thanh gốc. Chế độ tải video WebM giữ định dạng hiện có. Quét trước cần đợi cả đoạn hoàn tất và không áp dụng cho camera trực tiếp.

## Tệp thay đổi

| Tệp | Vai trò |
|---|---|
| `web/media/app.js`, `motion.js`, `index.html` | Lấy khung theo mốc trình chiếu, kiểm tra phản hồi và tuổi kết quả, quét trước cho video ngắn và bảng hiệu năng. |
| `src/safegate/vision/media_web.py`, `media_export.py` | Metadata frame tùy chọn, từ chối trùng/sai thứ tự và tái dùng pipeline xuất để tạo bảng mốc video. |
| `src/safegate/core/voting.py`, `src/safegate/vision/ppe_warnings.py` | Giới hạn tuổi bằng chứng bỏ phiếu cho video. |
| `tests/test_realtime_media.py`, `tests/media_realtime.test.cjs` | Hồi quy timestamp, trùng khung, kết quả cũ, tua, giới hạn tuổi bằng chứng và tra kết quả quét trước. |
| `docs/optimize/realtime_http.py`, `realtime_browser.cjs`, `realtime_models.py` | Chạy lại phép đo HTTP, Chrome và theo công đoạn model. |

## Phép đo HTTP loopback

Hai server được chạy trên cổng 8766 (bản cũ) và 8767 (bản mới). `realtime_http.py` mô phỏng một luồng JPEG 92%, cùng clip, năm lượt cho mỗi tốc độ sau khởi động. Mỗi lượt chạy khoảng 2,2 giây theo đồng hồ thật. Trình mô phỏng lấy khung mới nhất theo tốc độ phát và tái tạo khoảng chờ 75 ms của bản trước. Đây là phép đo capture mô phỏng → JPEG → HTTP → JSON, riêng Chrome được đo bên dưới. Các giá trị là trung bình ± độ lệch chuẩn mẫu. P95 trong bảng là trung bình của P95 từng lượt.

| Tốc độ phát | FPS AI trước | FPS AI sau | P95 trước (ms) | P95 sau (ms) |
|---|---:|---:|---:|---:|
| 0,25× | 3,06 ± 0,06 | 3,92 ± 0,25 | 273 ± 13 | 352 ± 77 |
| 0,5× | 2,88 ± 0,38 | 3,74 ± 0,39 | 340 ± 91 | 368 ± 106 |
| 0,75× | 3,03 ± 0,08 | 3,85 ± 0,12 | 309 ± 40 | 309 ± 37 |
| 1× | 2,88 ± 0,16 | 3,78 ± 0,17 | 315 ± 51 | 330 ± 60 |
| 1,5× | 2,93 ± 0,16 | 3,87 ± 0,09 | 324 ± 56 | 283 ± 16 |
| 2× | 3,11 ± 0,05 | 3,80 ± 0,11 | 290 ± 34 | 295 ± 24 |

Ở 1×, lượt quét tăng nhưng P95 từng yêu cầu chưa giảm. Mức sử dụng CPU server ở 1× là khoảng 571% trước và 697% sau nếu 100% đại diện cho một lõi logic. Số RSS của hai tiến trình độc lập thay đổi theo tình trạng cấp phát hệ điều hành nên không dùng để khẳng định giảm RAM. Dữ liệu chi tiết gồm JPEG, tuổi kết quả, số khung không được chọn, RSS và thời điểm cảnh báo tại `dist/realtime-review/http-before.json` và `http-after.json`.

## Đo trên Chrome và kết quả quét trước

Chạy Chrome headless trong hồ sơ riêng. Bản trước dùng HTML/JS tại commit `a53b1ae` và API cổng 8766. Bản sau tuần tự dùng API 8767. Mỗi mức tốc độ được đo năm lần ở cùng clip, mỗi lần khoảng 2,2 giây. FPS AI là số phản hồi HTTP thành công trên một giây. FPS phát lấy từ callback trình chiếu. P95 HTTP trong Chrome đo từ gửi JPEG đến khi nhận phản hồi HTTP. Phép đo không bao hết độ trễ vẽ lớp phủ trên màn hình vật lý.

| Tốc độ | FPS AI trước | FPS AI sau tuần tự | FPS phát trước | FPS phát sau tuần tự |
|---|---:|---:|---:|---:|
| 0,25× | 2,54 ± 0,25 | 1,81 ± 0,72 | 5,89 ± 0,02 | 5,90 ± 0,01 |
| 0,5× | 2,54 ± 0,25 | 2,45 ± 0,41 | 11,62 ± 0,25 | 11,51 ± 0,24 |
| 0,75× | 2,53 ± 0,25 | 2,63 ± 0,59 | 17,54 ± 0,19 | 17,69 ± 0,02 |
| 1× | 2,45 ± 0,25 | 2,72 ± 0,56 | 23,55 ± 0,06 | 23,14 ± 1,02 |
| 1,5× | 2,63 ± 0,20 | 2,45 ± 0,40 | 28,93 ± 1,29 | 27,92 ± 0,51 |
| 2× | 2,45 ± 0,25 | 2,27 ± 0,32 | 35,45 ± 1,67 | 35,38 ± 1,39 |

- **Chạy song song có tùy chọn.** Ở 1×, sau khi bật `--parallel-models`, Chrome đạt **3,63 ± 0,78 FPS AI**, **23,68 ± 0,22 FPS phát**, P95 HTTP **354 ± 180 ms**. P95 trước là **318 ± 11 ms**, sau tuần tự **321 ± 36 ms**. Thời điểm cảnh báo đầu tiên trên các lượt nhìn thấy cảnh báo là **1,86 ± 0,05 giây (5/5 lượt)** trước sửa, **1,60 ± 0,09 giây (4/5)** sau tuần tự và **1,28 ± 0,13 giây (4/5)** với song song. Các lượt không hiện cảnh báo được tách riêng, nên kết quả này chứng minh lấy mẫu được nhiều hơn ở 1× nhưng chưa chứng minh recall tốt hơn. Số đo 0,25× của Chrome giảm trong loạt tuần tự và không đủ để khẳng định tăng tốc ở mọi tốc độ.
- **Quét trước.** Trên clip thật, Chrome nhận **40 mốc**, cảnh báo đầu xuất hiện tại **1,00 giây theo video**, và tua đến quanh **5,02 giây** chọn mốc **5,00 giây**. Thời gian chờ trước khi phát theo mốc phụ thuộc độ dài tệp. Kết quả là tham chiếu cùng model và bộ xử lý offline. Chưa có nhãn thật để tính false positive, false negative, đổi ID hay tỷ lệ bỏ sót theo người. Trên đoạn Chrome 2× trực tiếp, cả hai bản tuần tự đều chưa hiện cảnh báo trong các lượt đo ngắn.
- **WebM.** Đo năm lượt sau khởi động bằng `realtime_offline.py`. Dùng clip 24 khung, 360 × 640, 24 FPS được lấy từ giây đầu cùng nguồn. Xuất WebM mất **2,89 ± 0,19 giây** trước và **2,57 ± 0,08 giây** ở bản mới bật song song. Mã băm pixel của cả 24 khung trùng nhau. Bản mới trả bốn mốc quét trước cho clip ngắn này trong **0,82 ± 0,02 giây**. Không ngoại suy các số này cho video khác.

## Theo công đoạn CPU

Đo `realtime_models.py` trên cùng bốn khung tại 0,375 / 1,25 / 3 / 5 giây. Mỗi cấu hình có năm lượt sau khởi động. Tiền xử lý và hậu xử lý dùng mốc của Ultralytics.

| Công đoạn | PPE, ms | Pose, ms |
|---|---:|---:|
| Tiền xử lý | 11,03 ± 1,25 | 2,34 ± 1,23 |
| Tính toán model | 138,45 ± 15,06 | 150,44 ± 70,29 |
| Hậu xử lý | 1,84 ± 0,17 | 0,68 ± 0,06 |

- Đo riêng hai model cho **295,60 ± 37,72 ms** khi chạy tuần tự và **208,36 ± 17,73 ms** khi chạy song song. Kết quả hộp thô trùng trên bốn mốc. Kiểm thêm qua HTTP ở **chín mốc cố định**, hai chế độ cho cùng hộp, trạng thái và track ID. Chế độ song song của web dùng một worker tái sử dụng cho PPE và luồng request hiện có cho Pose. Luồng video chỉ cho một khung vào inference, và worker được đóng khi server dừng. Cấu hình này chỉ áp dụng cho tệp video với ONNX đầu vào cố định và model bốn lớp.
- Pose 320 / 416 / 512 / 640 lần lượt mất **75,01 ± 4,58 / 106,58 ± 5,53 / 218,67 ± 82,00 / 197,61 ± 27,62 ms**. Số người và vùng đầu giống nhau trên bốn mốc, phạm vi này chưa đủ xác nhận độ chính xác ở cảnh đông và xa. Giữ cỡ Pose 416 cho video. File ONNX PPE cố định 640 × 640, nên giảm tham số yêu cầu không đổi kích thước tensor.
- ONNX Runtime CPU với tối ưu đồ thị đầy đủ, inter-op 1 và intra-op mặc định / 1 / 2 / 4 lần lượt đạt **125,41 ± 26,23 / 187,51 ± 30,18 / 121,74 ± 2,99 / 104,64 ± 2,80 ms** trên tensor đã chuẩn bị. Đầu ra thô khớp trong dung sai thử. Đường web giữ session do Ultralytics khởi tạo để tránh thay API nội bộ bằng một phép đo đơn lẻ. Chưa bật bỏ Pose, Kalman/ByteTrack, đổi kích thước PPE, INT8 hay train lại vì chưa chứng minh lợi ích trên dữ liệu có nhãn.
- Benchmark chuẩn `docs/optimize/benchmark.py` cho cùng SHA-256 kết quả ở bản trước và sau tuần tự. Độ trễ lần đo sau cao hơn từ **231,62 ± 6,78** lên **302,90 ± 51,05 ms/khung**, với detector và pose tuần tự cùng cấu hình. Tải máy và phương sai lượt sau cao hơn. Kết quả riêng này không chứng minh tăng tốc suy luận model.

## Kiểm thử và phần còn mở

Đã chạy **201 bài Python**, **12 bài JavaScript**, Ruff, mypy, Bandit và dry-run pipeline/Kaggle. WebM, PNG, xử lý thư mục, ZIP, demo qua cổng và API tiếp tục có kiểm thử hồi quy. API chế độ camera từ video fixture vẫn xác nhận **15/21** khung đầu trần và giữ **8/8** khung có mũ. Chưa đo webcam vật lý trong vòng này. Cần bộ video gán nhãn theo người để đo đổi ID, cảnh báo sai, bỏ sót chuyển động nhanh và chênh lệch ở 1,5×–2×. Quét trước hiện chờ toàn bộ đoạn ngắn, chưa chạy bộ đệm cuốn chiếu cho video dài.

## Cách chạy và cấu hình

Tại thư mục dự án, chạy bằng PowerShell. Phiên cổng 8765 hiện dùng tùy chọn song song cho tệp video. Có thể chọn cổng khác để so sánh mà không ngắt phiên đang mở.

```powershell
.\.venv\Scripts\python.exe scripts/run_media_web.py --parallel-models
.\.venv\Scripts\python.exe scripts/run_media_web.py --port 8767
```

Mở `http://127.0.0.1:8765`, tải lại trang bằng **Ctrl + F5**. Khi thử clip ngắn, chọn **Quét trước để phát đồng bộ**, đợi xử lý xong rồi chọn tốc độ hoặc tua. Mở **Hiệu năng nhận diện trực tiếp** để xem FPS, P50/P95, khung bỏ qua và dấu hiệu hộp ước lượng. `--debug-ppe` ghi log model theo khung cho phiên chạy riêng.

Các lệnh đối chiếu chạy trong repo, sau khi chuẩn bị server thử trên các cổng tương ứng. Script Chrome dùng một hồ sơ Chrome độc lập và cổng DevTools cục bộ 9234. Script **before** dùng HTML/JS từ `a53b1ae` và cần server bản cũ trên cổng 8766.

```powershell
$baselinePid = (Get-NetTCPConnection -LocalPort 8766 -State Listen).OwningProcess
$candidatePid = (Get-NetTCPConnection -LocalPort 8767 -State Listen).OwningProcess
.\.venv\Scripts\python.exe docs/optimize/realtime_http.py before 8766 $baselinePid
.\.venv\Scripts\python.exe docs/optimize/realtime_http.py after 8767 $candidatePid
node docs/optimize/realtime_browser.cjs before 8766
node docs/optimize/realtime_browser.cjs after 8767
node docs/optimize/realtime_browser.cjs parallel 8768
.\.venv\Scripts\python.exe -m docs.optimize.realtime_models
.\.venv\Scripts\python.exe docs/optimize/realtime_offline.py 8766 8768 dist/current-ppe-audit/videoplayback-first-24-360x640.mp4
```

Hồ sơ đo nằm trong `dist/realtime-review/`. Các trần TTL và giới hạn quét trước nằm trong `web/media/app.js`, `src/safegate/vision/ppe_warnings.py` và `src/safegate/vision/media_export.py`.

Sau khi đưa lên cổng 8765, tôi lặp lại năm lượt ở 1× với `--parallel-models` và quy tắc xử lý khi tạm dừng đã hoàn tất. Kết quả là **3,36 ± 0,69 FPS AI**, **23,67 ± 0,20 FPS phát**, P95 HTTP **299 ± 161 ms**. Cả năm lượt có cảnh báo đầu tiên ở **1,55 ± 0,32 giây** và không có phản hồi bị loại do quá tuổi trong các lượt này. Bản đo staging song song được lưu riêng tại `browser-parallel-staging.json` và bản xác nhận cổng 8765 tại `browser-parallel.json`.
