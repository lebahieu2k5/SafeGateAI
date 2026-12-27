# SH17 mapping, gold set và kế hoạch kiểm nhãn

## 1. Mapping đề xuất

Mapping phải dựa trên **ID trong `sh17.yaml`**, không dựa vào thứ tự README.

Cấu hình nguồn trong repo được đối chiếu lại với YAML tác giả ngày 2026-11-23. [SH17 sh17.yaml](https://raw.githubusercontent.com/ahmadmughees/SH17dataset/master/sh17.yaml)

| SH17 ID | SH17 name | Class dự án | Quyết định | Lý do |
|---:|---|---|---|---|
| 0 | person | `person` | Giữ | Người là đối tượng neo cho quan hệ không gian |
| 12 | head | `head` (lớp phụ) | Giữ ở dataset trung gian, không nhất thiết đưa vào model cuối | Dùng để định vị vùng đầu và phát hiện thiếu helmet; không phải PPE đang mặc |
| 10 | helmet | `hardhat` | Ánh xạ | Helmet là nhãn PPE đầu tương ứng gần nhất |
| 16 | safety-vest | `safety-vest` | Ánh xạ | Trùng nghĩa |
| 9 | gloves | `gloves` | Ánh xạ | Trùng nghĩa |
| 14 | shoes | **Không ánh xạ mặc định** | Loại khỏi 5-class PPE | `shoes` không chứng minh là `safety-boots`; tránh false label |
| 6 | foot | Không ánh xạ | Loại | Bộ phận cơ thể, không phải giày bảo hộ |
| 1/2 | ear/ear-mufs | Không ánh xạ | Loại | Không thuộc phạm vi ban đầu |
| 3/4/5/8 | face/face-guard/face-mask/glasses | Không ánh xạ trong baseline | Loại | Chưa chọn kính/face PPE cho model đầu tiên |
| 7/11/13/15 | tool/hands/medical-suit/safety-suit | Không ánh xạ | Loại | Không thuộc phạm vi baseline |

### Phạm vi khuyến nghị

Có hai cấu hình hợp lệ:

**Phương án M1 — 5 lớp theo mục tiêu ứng dụng:**

```text
person, head, hardhat, safety-vest, gloves
```

`head` là lớp phụ để gắn quan hệ vùng đầu; output PPE cần cảnh báo là `hardhat`/`safety-vest`/`gloves`. Giày bảo hộ chưa được học từ SH17.

**Phương án M2 — 4 lớp model + suy luận vùng:**

```text
person, hardhat, safety-vest, gloves
```

Vùng đầu có thể tính theo person box, không cần `head`; tuy nhiên giữ nhãn `head` trong dataset trung gian giúp kiểm tra chất lượng và huấn luyện thử. Tôi đề xuất M1 cho thí nghiệm đầu tiên, nhưng model cuối phải được chốt sau khi kiểm tra class distribution.

Không ánh xạ `shoes → safety-boots`. Để có `safety-boots`, cần bổ sung ảnh tự quay/gán nhãn có giày bảo hộ rõ ràng hoặc tìm dataset khác có class `safety-boots` được định nghĩa rõ.

## 2. Dùng `head` để suy luận thiếu mũ

Với mỗi detection `person`:

1. Tìm detection `head` thuộc person bằng tâm box nằm trong person box và ngưỡng overlap.
2. Kiểm tra detection `hardhat` có tâm nằm trong vùng head hoặc overlap vùng head vượt threshold.
3. Nếu có `head` nhưng không có `hardhat` sau temporal voting → `missing hardhat`.
4. Nếu không thấy `head` hoặc head bị che → `unknown`, không kết luận thiếu chỉ từ frame đó.
5. Chỉ phát cảnh báo khi track có đủ quan sát và tỷ lệ `missing` đạt ngưỡng rule.

Pseudo-code:

```text
for person in persons:
    head = associate(heads, person)
    helmet = associate(hardhats, head or derived_head_region(person))
    if head is absent or visibility is insufficient:
        state.hardhat = UNKNOWN
    else:
        state.hardhat = PRESENT if helmet exists else MISSING
    temporal_vote(track_id, state)
```

## 3. Split và chống leakage

SH17 công bố train/val file list nhưng không xác minh được test split chính thức. Vì ảnh được mô tả là ảnh Pexels và không có video ID công khai trong metadata đã đọc, chưa thể khẳng định các ảnh không tương quan cảnh/nguồn. Vì vậy:

- Dùng file list train/val của tác giả chỉ cho thí nghiệm tái lập.
- Không gọi val của SH17 là gold test SafeGate.
- Tạo gold set riêng từ video/ảnh bối cảnh cổng do người dùng quay hoặc người dùng được phép kiểm nhãn.
- Nếu metadata Pexels/source URL được tải, group theo source URL/ảnh gốc trước khi split.
- Dùng perceptual hash để phát hiện ảnh trùng/gần trùng giữa train/val/gold.

## 4. Gold set riêng cho SafeGate

Khuyến nghị 150–300 ảnh/khung hình, không dùng train:

| Nhóm | Tối thiểu gợi ý |
|---|---:|
| Đủ PPE | 30 |
| Thiếu mũ | 30 |
| Thiếu áo | 30 |
| Thiếu găng | 20 |
| Nhiều người | 20 |
| Ngược sáng/ánh sáng yếu | 20 |
| Che khuất/xa camera | 20 |

Đây là kế hoạch, chưa phải số ảnh đã thu thập. Video phải do người tham gia đồng ý quay; không dùng `smoke.mp4` vì watermark và không phù hợp.

## 5. Gán nhãn bằng CVAT cục bộ

1. Cài Docker Desktop hoặc CVAT theo hướng dẫn chính thức của CVAT.
2. Khởi động CVAT local theo tài liệu chính thức, không nhập token vào Git.
3. Tạo task `safegate-gold-v1`, upload ảnh/frames từ video của bạn.
4. Tạo labels: `person`, `head`, `hardhat`, `safety-vest`, `gloves`, tùy chọn `safety-boots` chỉ khi ảnh nhìn rõ.
5. Gán box theo `docs/labeling_guide.md` (file này sẽ được tạo trước bước tải/ánh xạ sau khi bạn xác nhận).
6. Người kiểm thứ hai duyệt ít nhất 20% ảnh; sửa mismatch.
7. Export YOLO 1.1; lưu task version, ngày export và checksum.
8. Không đưa gold set vào `data/ppe/images/train`; đặt riêng `data/gold/`.

## 6. Gán nhãn bằng Label Studio cục bộ

1. Cài Label Studio trong venv hoặc Docker theo tài liệu chính thức.
2. Tạo project object detection với RectangleLabels.
3. Thêm các label nêu trên, đặt `from_name`, `to_name` nhất quán.
4. Import ảnh local; không bật kết nối cloud/export tự động.
5. Gán nhãn, review, export YOLO.
6. Lưu JSON export gốc ngoài Git nếu có ảnh người thật; chỉ commit manifest/checksum.

## 7. Tiêu chí chấp nhận gold label

- Box người bao phủ phần người nhìn thấy, không đoán phần bị che hoàn toàn.
- `head` là vùng đầu nhìn thấy; không gán head cho người quá nhỏ không thể kiểm chứng.
- `hardhat` chỉ khi thấy mũ bảo hộ; mũ thời trang/đồ vật khác không gán.
- `safety-vest` cần nhìn thấy áo phản quang; áo màu thường không gán.
- `gloves` gán từng găng nhìn thấy; không suy đoán găng bị che.
- `shoes` không gán `safety-boots` nếu không xác minh tính bảo hộ.
- Khung bị mờ nặng/không thể quyết định đánh dấu ignore hoặc loại khỏi gold metric.
