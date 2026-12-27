# SafeGate AI — Giai đoạn 1: Phân tích yêu cầu và thiết kế

**Phiên bản:** 0.1 (baseline thiết kế, 2026-11-07)
**Phạm vi:** yêu cầu, rủi ro, lựa chọn công nghệ, kiến trúc và CSDL
**Tình trạng:** đã chốt baseline cho bài tập lớn; có thể mở rộng sau

> Các mục có chữ “cần xác minh” không phải kết quả thực nghiệm. Chưa có camera, dữ liệu, benchmark hoặc kiểm thử vận hành trong repository này.

## 1. Tóm tắt và giả định

SafeGate AI giám sát người đi qua vùng cổng, theo dõi từng người bằng track ID, kiểm tra PPE bắt buộc theo zone/ca làm việc và phát cảnh báo một lần cho mỗi lượt qua. Hệ thống không tự thay thế quyết định an toàn của cán bộ OHS; barrier mặc định chỉ mô phỏng cho đến khi có phê duyệt an toàn và nghiệm thu liên động.

### Giả định baseline

| Hạng mục | Baseline | Cần xác nhận |
|---|---|---|
| Nguồn ảnh | Camera điện thoại hoặc video quay sẵn; có thể dùng webcam | phương thức truyền camera điện thoại |
| Phần cứng | Laptop AMD Ryzen 5 đời cũ, RAM 8 GB, CPU | model CPU/GPU cụ thể; không bắt buộc GPU |
| Zone đầu tiên | Công trường/nhà máy; mũ + áo + găng + giày | vị trí cổng và điều kiện ánh sáng |
| Ngoại lệ | Có thể mở rộng khách có thẻ | loại thẻ và nguồn xác thực |
| Lưu trữ | SQLite edge, PostgreSQL tùy chọn | thời hạn lưu và vị trí lưu |
| UI | Streamlit tối giản + FastAPI tùy chọn | không cần React cho bài tập lớn |
| Riêng tư | face blur mặc định với evidence | căn cứ pháp lý, thông báo/đồng thuận nội bộ |

## 2. Yêu cầu chức năng

### 2.1 Nhận diện và mở rộng lớp

Đầu vào gồm camera điện thoại, webcam và video file. Để phù hợp laptop 8 GB RAM, demo mặc định chỉ xử lý một luồng hình ảnh và có thể dùng video quay trước. Class baseline: `person`, `hardhat`, `safety-vest`, `gloves`, `safety-boots`; các trạng thái thiếu được suy luận từ vùng PPE thay vì bắt buộc huấn luyện class `no-*`. `goggles` là lớp mở rộng tùy dữ liệu. Tên class không được hard-code trong gate logic; detector đọc label map và rule engine đọc `ppe_type` chuẩn hóa.

Hai chiến lược sẽ được cài và so sánh:

**A — phát hiện trực tiếp có/không có PPE.** Mô hình học các class `hardhat`, `no-hardhat`, ...

- Ưu điểm: pipeline suy luận đơn giản, dễ hiển thị lý do vi phạm, phù hợp khi dữ liệu “không có” được gán nhãn tốt.
- Nhược điểm: class “no-PPE” khó định nghĩa nhất quán (không thấy do che khuất khác với chắc chắn không có), dễ phụ thuộc góc camera và mất cân bằng.

**B — phát hiện `person` + PPE, suy luận thiếu bằng quan hệ không gian.** Tạo vùng đầu/thân tương đối theo bounding box người; PPE hợp lệ nếu box PPE có giao với vùng tương ứng và vượt ngưỡng cấu hình.

- Ưu điểm: mở rộng loại PPE tốt hơn, không cần học mọi biến thể “không có”, diễn giải được bằng vị trí.
- Nhược điểm: nhạy với box người, tư thế, người quay ngang, che khuất và PPE nằm ngoài vùng quy ước; cần trạng thái `unknown` để không kết luận thiếu khi quan sát không đủ.

**Quyết định baseline:** dùng **B làm chiến lược mặc định cho quyết định vi phạm**, đồng thời mô tả A trong báo cáo như baseline đối chứng. Đối với bài tập lớn, ưu tiên mô hình nano và inference CPU; không cam kết đạt mục tiêu GPU công nghiệp trên laptop hiện tại. Trong trường hợp B cho `unknown`, không phát cảnh báo chỉ từ một frame; temporal voting và trạng thái quan sát đủ sẽ quyết định.

### 2.2 Tracking và cổng

- ByteTrack là lựa chọn mặc định vì ghép cả detection điểm tin cậy thấp vào track để giảm mất ID khi che khuất; BoT-SORT là phương án thay thế nếu camera rung/đổi cảnh hoặc cần ReID.
- ROI và line lưu bằng JSON/YAML và DB. Điểm dùng để qua line là chân người (bottom-center), không phải tâm box.
- Hướng đi dùng tích có hướng: với line có vector `v = p2 - p1`, điểm dịch chuyển `d = current - previous`, dấu của `cross(v, d)` cho biết phía; cần cấu hình hướng hợp lệ và vùng dead-band để tránh rung line.
- Mỗi track lưu cửa sổ N quan sát. Một PPE bị thiếu khi tỷ lệ frame trạng thái `missing` đạt `vote_ratio` (baseline 60%) trên số quan sát hợp lệ; `unknown` không tính vào mẫu số nếu chưa đạt `min_observations`.
- Mỗi `track_id` chỉ tạo một alert cho một crossing; cooldown và cơ chế dọn track hết hạn phải cấu hình được.

### 2.3 Rule engine

Rule gồm zone, lịch hiệu lực, nhóm PPE bắt buộc, ngoại lệ, severity và hành động. Ví dụ Zone B yêu cầu thêm kính và găng. Severity baseline: 0 = đủ; `warning` = thiếu 1 loại; `violation` = vi phạm PPE; `critical` = thiếu từ 2 loại trở lên. Đây là phân loại vận hành, không phải đánh giá rủi ro pháp lý cuối cùng.

### 2.4 Cảnh báo, bằng chứng và vận hành

- Tại chỗ: overlay box/nhãn, âm thanh và adapter GPIO/relay/Modbus; luôn có `SimulatorActuator`.
- Từ xa: Telegram, email, webhook qua hàng đợi retry, exponential backoff và dead-letter state.
- Bằng chứng: ảnh trước/sau sự kiện và clip mục tiêu 5 giây quanh sự kiện (5 giây là yêu cầu sản phẩm, cần xác nhận cách hiểu là tổng hay mỗi phía). Làm mờ mặt trước khi lưu nếu bật chính sách.
- Retention job xóa ảnh, clip và event theo số ngày; audit log không bị xóa sớm hơn chính sách lưu vết.
- Khi mất camera: reconnect với backoff, health state, log có cấu trúc và tự khởi tạo lại frame grabber; không tạo event giả khi không có frame.

## 3. Yêu cầu phi chức năng và tiêu chí nghiệm thu

| Nhóm | Mục tiêu | Cách đo |
|---|---|---|
| AI | mAP@0.5 PPE chính ≥ 0.90 | tập test tách theo video/camera; cần chạy thực nghiệm |
| Vi phạm | recall event ≥ 95%, false alarm ≤ 5% lượt | đối sánh ground truth theo người/lượt, không chỉ frame |
| Hiệu năng | ≥15 FPS GPU; ≥5 FPS CPU model nhẹ | đo warm-up sau, batch=1, ghi rõ độ phân giải |
| Độ trễ | cảnh báo ≤1.5 s từ crossing | timestamp frame/crossing/alert monotonic |
| Ổn định | chạy liên tục ≥24h, tự phục hồi RTSP | soak test, ghi memory/CPU/reconnect/error |
| Bảo mật | JWT, hash password, RBAC, audit | test API và review secret |
| Chất lượng | logic nghiệp vụ coverage ≥70% | pytest coverage report |

Không được coi các giá trị trên là đạt cho đến khi có log, dataset version, commit, cấu hình và báo cáo tái lập.

## 4. Kiến trúc đề xuất

```mermaid
flowchart LR
  C[Webcam / RTSP / File] --> G[Frame Grabber\nthread + bounded queue]
  G --> D[Detector Adapter\nUltralytics / ONNX / OpenVINO]
  D --> T[Tracker Adapter\nByteTrack / BoT-SORT]
  T --> GL[Gate Logic\nROI + line + direction]
  GL --> R[Rule Engine\nzone + shift + exceptions]
  R --> V[Temporal Voting\nper track]
  V --> A[Alert Manager\nlocal + remote queue]
  V --> S[Evidence Service\nblur + image/clip]
  A --> DB[(SQLite/PostgreSQL)]
  S --> FS[(Evidence storage)]
  DB --> API[FastAPI REST + WebSocket]
  API --> UI[Streamlit / React]
  A --> HW[GPIO / Relay / Modbus\nhoặc Simulator]
```

### Ranh giới module

```text
src/safegate/
  capture/       # nguồn ảnh, reconnect, timestamp
  detection/     # model adapter, label map, inference
  tracking/      # track state và adapter tracker
  gate/          # geometry, crossing, direction, voting
  rules/         # zone, shift, exception, severity
  alerts/        # queue, retry, channel adapters, actuator
  evidence/      # snapshot, clip buffer, face blur, retention
  persistence/   # SQLAlchemy models/repositories
  api/           # auth, REST, WebSocket, health
  config/        # Pydantic settings và YAML loader
```

Frame queue phải là bounded queue để backpressure không làm phình RAM. Đường xử lý inference không được thực hiện trực tiếp trong request API. Timestamps dùng clock đơn điệu cho latency và UTC cho DB/audit.

## 5. Luồng dữ liệu và tuần tự

```mermaid
sequenceDiagram
  participant Cam as Camera
  participant Pipe as Pipeline
  participant DB as DB/Storage
  participant User as Dashboard/OHS
  Cam->>Pipe: frame + capture_ts
  Pipe->>Pipe: detect -> track -> line crossing
  Pipe->>Pipe: voting + zone rule + exception
  alt vi phạm đã xác nhận
    Pipe->>DB: event + track + evidence metadata
    Pipe->>User: WebSocket event
    Pipe->>Pipe: enqueue local/remote alert
  else đủ PPE hoặc chưa đủ quan sát
    Pipe->>DB: optional telemetry/audit
  end
```

## 6. Thiết kế CSDL sơ bộ

```mermaid
erDiagram
  CAMERAS ||--o{ TRACKS : produces
  ZONES ||--o{ EVENTS : scopes
  TRACKS ||--o{ EVENTS : crosses
  EVENTS ||--o{ ALERTS : triggers
  EVENTS ||--o{ EVIDENCE : has
  ZONES ||--o{ RULES : contains
  USERS ||--o{ AUDIT_LOGS : creates
  CAMERAS ||--o{ ZONES : observes

  CAMERAS { string id PK string name string source_uri string status }
  ZONES { string id PK string camera_id FK json roi json line json timezone }
  RULES { string id PK string zone_id FK json required_ppe json schedule json exceptions }
  TRACKS { string id PK string camera_id FK string external_track_id datetime first_seen datetime last_seen }
  EVENTS { string id PK string track_id FK string zone_id FK string direction string severity json missing_ppe datetime occurred_at }
  ALERTS { string id PK string event_id FK string channel string status int attempts datetime sent_at }
  EVIDENCE { string id PK string event_id FK string kind string uri bool face_blurred datetime expires_at }
  USERS { string id PK string username string password_hash string role bool active }
  AUDIT_LOGS { string id PK string user_id FK string action string resource datetime created_at }
```

### Quy tắc dữ liệu quan trọng

1. `events` lưu snapshot của rule/PPE tại thời điểm quyết định để thay đổi cấu hình về sau không làm sai lịch sử.
2. Unique logic chống lặp theo `(camera_id, external_track_id, crossing_session)`; không dùng track ID đơn độc giữa các phiên camera.
3. Evidence chỉ lưu đường dẫn/object key và checksum; không lưu binary lớn trong SQLite.
4. Index: `events(occurred_at)`, `events(zone_id, severity)`, `alerts(status, next_retry_at)`, `tracks(camera_id, last_seen)`.
5. Migration dùng Alembic; SQLite chỉ cho phép một writer nên alert/evidence worker phải kiểm soát transaction và retry lock.

## 7. Cấu hình và API boundary

Các cấu hình hình học, rule, threshold và retention phải có schema version. Không cho phép thay đổi ngưỡng nguy hiểm mà không ghi audit log.

REST dự kiến: `POST /auth/login`, `GET /cameras`, `GET /events`, `GET /events/{id}`, `POST /zones`, `PUT /rules/{id}`, `GET /health/live`, `GET /health/ready`, `WS /ws/events`. RBAC: Admin sửa cấu hình; Supervisor xem/xuất và xác nhận alert; Viewer chỉ xem dữ liệu được cấp quyền.

## 8. Phân tích rủi ro và biện pháp

| Rủi ro | Tác động | Giảm thiểu/kiểm chứng |
|---|---|---|
| Ngược sáng, mưa, đêm | bỏ sót hoặc false alarm | dữ liệu hiện trường theo điều kiện; IR/đèn; threshold theo calibration; phân tích lỗi riêng |
| Che khuất/nhiều người | nhầm PPE giữa người | ROI head/body, track consistency, camera góc cao; không kết luận từ một frame |
| “Không thấy” bị coi là “không có” | cảnh báo sai/OHS | trạng thái unknown, min observations, temporal voting và review evidence |
| ID switch | gán nhầm vi phạm | ByteTrack benchmark với BoT-SORT; line crossing chỉ chốt khi trajectory đủ dài |
| Camera mất/kẹt frame | mất giám sát | watchdog, reconnect backoff, health endpoint, cảnh báo camera offline |
| Queue đầy/RAM tăng | latency và crash | bounded queue, drop policy có log, monitoring memory |
| Relay/barrier lỗi | rủi ro an toàn vật lý | fail-safe, dry-run, interlock độc lập, quyền hạn chế; không mặc định điều khiển barrier |
| Model drift | giảm recall theo thời gian | sampling dữ liệu khó, revalidation theo phiên bản, rollback model |
| Lộ ảnh người lao động | rủi ro pháp lý | blur, tối thiểu hóa, retention, encryption at rest/in transit, phân quyền/audit |
| SQLite lock/ổ đĩa đầy | mất event | transaction ngắn, disk monitor, backup/rotate, PostgreSQL khi nhiều camera |

## 9. Riêng tư, pháp lý và OHS

Thiết kế cần được rà soát với bộ phận pháp chế/OHS của đơn vị. Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân cần được xem xét khi hình ảnh có thể nhận diện người. Baseline áp dụng: thông báo mục đích và phạm vi giám sát; thu thập tối thiểu; không nhận dạng khuôn mặt; blur trước lưu nếu phù hợp; phân quyền; mã hóa; thời hạn xóa; audit truy cập; quy trình xử lý yêu cầu của chủ thể dữ liệu. Việc có cần đồng thuận, căn cứ xử lý, đánh giá tác động và thông báo cụ thể phải do đơn vị chịu trách nhiệm xác minh theo bối cảnh sử dụng, không suy diễn từ tài liệu kỹ thuật.

Về OHS, hệ thống là công cụ hỗ trợ. Khi confidence thấp, camera mất hoặc có tranh chấp, phải có quy trình kiểm tra thủ công; không để model tự động mở/đóng cổng theo cách tạo nguy hiểm. Mọi actuator thật cần FAT/SAT, nút bypass khẩn cấp và đánh giá fail-safe riêng.

## 10. Kế hoạch benchmark sẽ thực hiện ở Giai đoạn 2

### Mô hình

So sánh ít nhất YOLO n/s/m và một kiến trúc khác (RT-DETR hoặc YOLOv5 phiên bản được khóa commit). Bảng dưới chỉ là mẫu:

| Model | Input | Params/size | mAP50 | mAP50-95 | Recall event | FPS GPU | FPS CPU | Ghi chú |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| YOLO-n | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | **chưa chạy** |
| YOLO-s | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | **chưa chạy** |
| YOLO-m | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | **chưa chạy** |
| RT-DETR/YOLOv5 | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | **chưa chạy** |

Đo theo batch=1, warm-up, cùng độ phân giải, cùng video test và ghi rõ FP32/FP16/INT8. Tách train/val/test theo video hoặc camera, không tách ngẫu nhiên frame liên tiếp.

### Metric event-level

Một lượt được coi là phát hiện đúng nếu track đúng crossing direction và quyết định PPE khớp ground truth trong cửa sổ thời gian cấu hình. Báo cáo riêng frame-level và event-level; false alarm tính trên số lượt người, không lấy số frame làm mẫu số.

## 11. Quyết định công nghệ và phương án thay thế

| Thành phần | Chọn | Thay thế/đánh đổi |
|---|---|---|
| Runtime | Python 3.10+, PyTorch, Ultralytics | ONNX Runtime/OpenVINO/TensorRT cho edge |
| API | FastAPI + Pydantic | Flask ít async hơn; không chọn baseline |
| DB | SQLAlchemy + SQLite | PostgreSQL khi nhiều writer/camera |
| UI | Streamlit cho prototype | React khi cần UX/đa người dùng production |
| Tracker | ByteTrack | BoT-SORT khi cần ReID/camera khó |
| Queue | in-process bounded queue ban đầu | Redis/RabbitMQ khi scale nhiều worker |
| Evidence | filesystem/object storage interface | S3/MinIO khi triển khai phân tán |
| Deploy | Docker Compose | systemd/Jetson native nếu giới hạn tài nguyên |

Lựa chọn “prototype trước, adapter hóa từ đầu” giảm thời gian tạo demo nhưng không hy sinh khả năng thay thế backend. Các phần phụ thuộc GPU/driver sẽ được kiểm tra ở Giai đoạn 2–5, không tuyên bố tương thích trước khi chạy.

## 12. Phạm vi rút gọn cho bài tập lớn

Phiên bản nộp trường chỉ cần chứng minh được một pipeline chạy được: camera điện thoại/video → detector PPE → overlay → suy luận thiếu PPE → cảnh báo âm thanh hoặc thông báo trên màn hình → lưu event SQLite tùy chọn. Tracking đa người, FastAPI/WebSocket, Telegram, Docker, PostgreSQL và actuator thật là phần mở rộng, không được làm chậm demo lõi.

Với RAM 8 GB, cấu hình khuyến nghị là Python 3.10/3.11, batch size 1, tối đa một worker inference, video 640–720p, resize model 416/512, queue ngắn và giải phóng frame cũ khi pipeline chậm. Có thể dùng video file để demo tái lập thay vì phụ thuộc Wi-Fi điện thoại.

## 13. Cổng chuyển sang Giai đoạn 2

Các giả định đầu vào đã được chốt cho bài tập lớn: camera điện thoại/video, một luồng, laptop CPU AMD Ryzen 5 đời cũ với RAM 8 GB, bối cảnh công trường/nhà máy và PPE baseline gồm mũ, áo phản quang, găng tay, giày bảo hộ. Giai đoạn 2 tiếp tục với cấu hình nhẹ; mọi kết quả sẽ được ghi là đo thực tế hoặc “cần điền sau khi chạy”.
