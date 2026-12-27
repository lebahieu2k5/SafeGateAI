# Quy ước gán nhãn SafeGate Gold Set v1

Tài liệu này là quy ước để người duyệt dùng khi gán nhãn gold set. Gold set không được đưa vào train.

## Lớp

```text
person, head, hardhat, safety-vest, gloves
```

`safety-boots` chỉ thêm khi người duyệt xác định rõ giày bảo hộ; không dùng `shoes` thông thường làm nhãn `safety-boots`.

## Quy tắc

- Box ôm phần nhìn thấy, không mở rộng vào vùng bị che hoàn toàn.
- Người bị cắt bởi mép ảnh vẫn gán box phần nhìn thấy nếu đủ để xác định người.
- Người quá nhỏ hoặc ảnh mờ đến mức không thể xác định PPE: đánh dấu ignore/loại khỏi metric theo protocol đã ghi.
- Không gán `no-hardhat`, `no-vest`; thiếu PPE là trạng thái suy luận theo track.
- Nếu PPE chỉ thấy một phần nhưng nhận diện chắc chắn, gán phần thấy được và ghi thuộc tính occluded trong file review.
- Nếu không thể phân biệt găng/đồ vật/giày bảo hộ, không gán nhãn.

## Review

- Người thứ hai kiểm tra tối thiểu 20% ảnh.
- Mọi sửa sau review ghi người sửa/ngày trong manifest, không sửa âm thầm.
- Lưu ảnh/JSON/YOLO export ngoài Git nếu ảnh có thể nhận diện người.
