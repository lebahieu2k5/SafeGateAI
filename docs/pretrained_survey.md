# Khảo sát model PPE có sẵn

**Ngày tra cứu:** 2026-11-07
**Phạm vi:** khảo sát metadata từ API/trang nguồn; **chưa tải trọng số và chưa chạy zero-shot/baseline**.
**Quy tắc:** license tag/API không được coi là thay thế cho việc đọc file LICENSE và model card trước khi tải/chạy.

## Bảng ứng viên

| Model | Nguồn gốc | Kiến trúc/định dạng | Lớp đầu ra xác minh được | Dữ liệu | License | Kích thước/metadata | Cập nhật | Quyết định |
|---|---|---|---|---|---|---|---|---|
| `qualcomm/PPE-Detection` | [Hugging Face](https://huggingface.co/qualcomm/PPE-Detection) | PyTorch; pipeline object-detection | API không trả class map | API không trả training dataset | BSD-3-Clause tag + cardData | `usedStorage=2,422,492,081` bytes; siblings chỉ hiện README/LICENSE/release_assets, chưa thấy file weights trong API | 2026-11-05 | **Chưa tải**: cần đọc README/LICENSE và xác định cách lấy weights |
| `Nexus3/yolov8n-ppe-detection-6classes` | [Hugging Face](https://huggingface.co/Nexus3/yolov8n-ppe-detection-6classes) | YOLOv8 nano; có `best.pt`, dataset zip, tag ONNX | “6 classes” trong tên; API không trả danh sách class | API không xác minh nguồn dataset | MIT tag + cardData | `usedStorage=673,315,682` bytes; downloads=0 | 2026-08-07 | **Ứng viên cần xác minh**: đọc LICENSE/README và class map trước khi tải |
| `wntrsldr/yolov8n-ppe-detection-6classes` | [Hugging Face](https://huggingface.co/wntrsldr/yolov8n-ppe-detection-6classes) | YOLOv8 nano; có `best.pt`, dataset zip | “6 classes” trong tên; API không trả class map | API không xác minh nguồn dataset | MIT tag + cardData | `usedStorage=673,315,682` bytes; downloads=0 | 2026-05-14 | **Ứng viên cần xác minh**: đọc LICENSE/README và class map trước khi tải |
| `gauravp22/vyra-yolo-ppe-detection` | [Hugging Face](https://huggingface.co/gauravp22/vyra-yolo-ppe-detection) | YOLOv8/Ultralytics; có `best.pt`, `best.onnx` | API chỉ tag helmet/PPE; không trả class map | CardData ghi dataset `roboflow/personal-protective-equipment-combined-model` | CC BY 4.0 tag + cardData | `usedStorage=156,325,159` bytes; downloads=44 | 2026-06-07 | **Ứng viên ưu tiên kiểm tra**: có ONNX và license tag rõ, nhưng phải xác minh lớp/điều kiện dataset |
| `harsh-77/ppe-detection` | [Hugging Face](https://huggingface.co/harsh-77/ppe-detection) | YOLO11/Ultralytics; `best.pt` | API không trả class map | CardData ghi `custom` | AGPL-3.0 tag + cardData | `usedStorage=6,434,790` bytes; downloads=39 | 2026-07-16 | **Không ưu tiên**: AGPL cần rà soát tác động; class/data không rõ |
| `luiscrmartins/yolo11n-trained-ppe-model` | [Kaggle Models search/API](https://www.kaggle.com/models) | YOLOv11n; `.pt` theo mô tả | Mô tả tác giả: Hardhat, Mask, No-Hardhat, No-Mask, No-Safety Vest, Person, Safety Cone, Safety Vest, Machinery, Vehicle (10 lớp) | Mô tả ghi Construction Site Safety Image Dataset - Roboflow | License model/download **chưa lấy được từ endpoint model cụ thể** | Tác giả công bố: mAP50 0.707, mAP50-95 0.467, Precision 0.835, Recall 0.628; các số này **chưa kiểm chứng** | API listing ghi cần xem metadata model cụ thể | **Chưa tải**: lớp thừa nhiều, license model chưa xác minh |
| `yolo11n.pt` / `yolo11s.pt` | [Ultralytics YOLO11 docs](https://docs.ultralytics.com/models/yolo11/) | YOLO11 detection; pretrained `.pt`, export được | COCO pretrained, **không phải PPE** | COCO theo tài liệu model; không dùng trực tiếp làm PPE detector | Cần rà soát AGPL-3.0/điều kiện thương mại của Ultralytics | Model n/s được tài liệu chính thức liệt kê; kích thước file local chưa đo | YOLO11 phát hành 2024-09-27 theo docs | **Baseline fine-tune** nếu không chọn PPE checkpoint hợp lệ |

## Đánh giá ứng viên

### Ứng viên ưu tiên đề xuất

`gauravp22/vyra-yolo-ppe-detection` là ứng viên cần kiểm tra đầu tiên vì metadata API thể hiện:

- Có cả `best.pt` và `best.onnx`.
- Có tag `license:cc-by-4.0`.
- Có liên kết dataset trong cardData.
- Dung lượng metadata khoảng 156 MB, không vượt ngưỡng tải 2 GB.

Tuy nhiên, **chưa được phép coi là model dùng được** vì chưa đọc nội dung README/LICENSE, chưa biết chính xác class order, chưa biết kích thước file từng artifact và chưa chạy trên gold set.

### Baseline an toàn nhất về tái lập

Nếu không xác minh được một PPE checkpoint, dùng `yolo11n.pt` chính thức làm điểm khởi đầu và fine-tune trên dataset đã được chọn. Đây không phải model PPE zero-shot. Ultralytics docs xác nhận YOLO11 hỗ trợ train/val/inference/export, nhưng license AGPL-3.0 và điều kiện sử dụng phải được ghi rõ trước khi phân phối.

## Số liệu tác giả công bố và số liệu đã đo

Không có số đo nào trong bảng trên là kết quả tôi chạy. Riêng model Kaggle `luiscrmartins/yolo11n-trained-ppe-model` có các số do tác giả mô tả:

```text
mAP50=0.707, mAP50-95=0.467, Precision=0.835, Recall=0.628
```

Trạng thái: **tác giả công bố, chưa kiểm chứng**. Không dùng các số này để điền kết quả SafeGate.

## Điều kiện tải/chạy ở pha sau

Chỉ tải sau khi người dùng chọn ứng viên và chấp nhận kiểm tra license. Khi tải phải ghi:

```text
source URL
model ID/revision SHA
file name
file size
SHA-256
license file/card
download date
```

Không tải `.pkl`/`.pth` lạ; ưu tiên `best.onnx` nếu tương thích, hoặc `.pt` từ nguồn đã xác minh. Sau khi tải phải chạy trên gold set do người duyệt, không đánh giá trên ảnh train.
