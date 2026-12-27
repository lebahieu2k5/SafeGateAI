# Dữ liệu demo

Đặt dữ liệu theo cấu trúc YOLO:

```text
data/ppe/
  images/{train,val,test}/
  labels/{train,val,test}/
```

Mỗi file label là một dòng:

```text
class_id x_center y_center width height
```

Tất cả tọa độ phải chuẩn hóa trong `[0, 1]`. Không commit ảnh có thể nhận diện người nếu chưa có quyền sử dụng. Dùng `python scripts/check_dataset.py --data data/ppe` để kiểm tra cặp ảnh/nhãn.
