# Nguồn dữ liệu và model

**Trạng thái hiện tại:** chỉ khảo sát metadata; chưa tải dataset/model trong Pha 1–2 này.

| Tài nguyên | Link gốc/API | License metadata | Ngày truy cập | Tải/checksum | Trạng thái |
|---|---|---|---|---|---|
| SH17 | https://www.kaggle.com/datasets/mugheesahmad/sh17-dataset-for-ppe-detection | CC BY-NC-SA 4.0 theo Kaggle API | 2026-11-07 | Chưa tải; dung lượng API 14,096,291,832 bytes | Chờ chọn; không tải local vì >2 GB |
| Pictor-PPE | https://github.com/ciber-lab/pictor-ppe | Chưa xác minh | 2026-11-07 | Chưa tải | Chưa dùng |
| CHV PPE | https://github.com/search?q=CHV+PPE+dataset&type=repositories | Chưa xác minh nguồn chính thức | 2026-11-07 | Chưa tải | Chưa dùng |
| Roboflow PPE search | https://universe.roboflow.com/search?q=ppe | Chưa xác minh; trang trả HTTP 403 trong lần tra cứu | 2026-11-07 | Chưa tải | Chưa dùng |
| `gauravp22/vyra-yolo-ppe-detection` | https://huggingface.co/gauravp22/vyra-yolo-ppe-detection | CC BY 4.0 tag/cardData; cần đọc LICENSE | 2026-11-07 | Chưa tải | Model ứng viên, chờ chọn |
| `Nexus3/yolov8n-ppe-detection-6classes` | https://huggingface.co/Nexus3/yolov8n-ppe-detection-6classes | MIT tag/cardData; cần đọc LICENSE | 2026-11-07 | Chưa tải | Model ứng viên, chờ chọn |

## Quy tắc checksum sau khi được phép tải

```powershell
Get-FileHash -Algorithm SHA256 <file>
```

Không ghi token/API key vào file này hoặc Git. Không tải dữ liệu người thật từ mạng xã hội; dữ liệu video tự quay phải có sự đồng ý của người tham gia.
