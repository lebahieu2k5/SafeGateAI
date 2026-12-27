# SafeGate AI — Giai đoạn 2: Dữ liệu, huấn luyện và đánh giá

> Các mục dưới đây ghi thiết kế ban đầu. Demo hiện yêu cầu mũ, áo và găng. Nguồn SH17 dùng schema person/head/hardhat/safety-vest/gloves. Huấn luyện chạy trên Kaggle hoặc Colab. [Trạng thái](STATUS.md) · [Mapping SH17](sh17_mapping_and_gold_set.md)

## 1. Mục tiêu thực tế của bài tập lớn

Giai đoạn này tạo một mô hình PPE nhỏ chạy được trên laptop AMD Ryzen 5 đời cũ, RAM 8 GB. Mục tiêu trước mắt là chứng minh pipeline và báo cáo đánh giá có thể tái lập; các chỉ tiêu công nghiệp như 15 FPS GPU, mAP ≥ 0.90 hoặc recall event ≥ 95% chỉ được kết luận sau thực nghiệm và không mặc định đạt trên phần cứng hiện tại.

## 2. Phạm vi lớp và chiến lược

Mô hình baseline dùng các lớp:

```text
0 person
1 hardhat
2 safety-vest
3 gloves
4 safety-boots
```

Quyết định thiếu PPE dùng chiến lược quan hệ không gian: từ box `person` tạo vùng đầu, thân trên, tay và chân tương đối; nếu không có detection PPE phù hợp trong vùng sau temporal voting thì đánh dấu thiếu. Do box găng tay/giày nhỏ và khó quan sát, báo cáo phải ghi riêng trạng thái `unknown` thay vì tự động coi mọi lần không thấy là “thiếu”.

## 3. Nguồn dữ liệu và quyền sử dụng

Có thể khảo sát SH17, Pictor-PPE, CHV và các bộ trên Roboflow Universe. Trước khi tải hoặc đưa vào sản phẩm phải kiểm tra trang giấy phép, phiên bản, điều kiện ghi công, quyền dùng thương mại và ngày truy cập. Trong bài tập lớn, cách an toàn nhất là dùng dữ liệu tự quay/tự gán nhãn hoặc chỉ dùng bộ có license rõ ràng, lưu `dataset_manifest.json` gồm URL, phiên bản, license, checksum và nguồn.

Không ghi tên/license cụ thể như một sự thật nếu chưa lưu bản sao hoặc đường dẫn kiểm chứng. Ảnh người lao động tại hiện trường cần thông báo và quy trình được đơn vị cho phép; ưu tiên quay tình huống tình nguyện/diễn tập.

## 4. Thu thập và gán nhãn

1. Quay 5–10 video ngắn ở công trường/nhà máy mô phỏng: đủ PPE, thiếu mũ, thiếu áo, thiếu găng, thiếu giày, nhiều người, ngược sáng và che khuất.
2. Tách theo **video**, không tách ngẫu nhiên frame liên tiếp. Video của cùng một cảnh chỉ thuộc một split.
3. Gán bounding box cho `person` và PPE đang nhìn thấy. Không gán box “không có” vì không có vật thể để gán; trạng thái thiếu được sinh ở tầng logic.
4. Dùng CVAT, Label Studio hoặc Roboflow; kiểm tra 10–20% nhãn bằng người thứ hai.
5. Quy ước: box ôm phần nhìn thấy, không gán PPE bị che hoàn toàn; người quá nhỏ/không thể kết luận ghi `ignore` hoặc loại khỏi metric PPE tùy protocol.

### Split đề xuất

| Split | Nội dung | Tỷ lệ gợi ý |
|---|---|---:|
| train | video điều kiện thường và một phần khó | 70% |
| val | video khác camera/góc/quang cảnh | 15% |
| test | video hoàn toàn chưa thấy, có tình huống khó | 15% |

Đây là tỷ lệ đề xuất, không phải kết quả thực nghiệm.

## 5. Huấn luyện CPU-friendly

- Transfer learning từ model nano đã được huấn luyện trước.
- Input 416 trước; chỉ tăng lên 512 nếu RAM/thời gian cho phép.
- Batch nhỏ nhất mà máy chạy ổn; nếu không đủ RAM dùng batch 1 và gradient accumulation hoặc giảm ảnh.
- Augmentation vừa phải: brightness/contrast, blur, motion blur, occlusion nhẹ, noise; mosaic có thể dùng khi huấn luyện nhưng cần đánh giá lại vì cảnh cổng có hình học thật.
- Early stopping và lưu best checkpoint theo validation metric.
- Theo dõi bằng log CSV/TensorBoard nếu cài được; luôn lưu command, version và config.

Không dùng augmentation làm thay đổi sai nhãn PPE, ví dụ crop mất mũ nhưng vẫn giữ nhãn mũ.

## 6. Lệnh dự kiến ở bước triển khai

Các lệnh huấn luyện sau là kế hoạch, chưa chạy vì repository chưa có ảnh/nhãn và checkpoint. Phần kiểm tra dataset đã có thể chạy ngay:

```powershell
.\.venv\Scripts\python.exe scripts/check_dataset.py --data data/ppe
```

Mở `notebooks/kaggle_train_sh17.ipynb` trên Kaggle và cung cấp dữ liệu có quyền sử dụng. Liên kết môi trường và YAML đầu ra phải khớp model được chọn.

## 7. Ma trận đánh giá

| Model | mAP50 | mAP50-95 | Precision | Recall | F1 | FPS CPU | RAM peak | Trạng thái |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Nano baseline | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | chưa chạy |
| Nano + ONNX/OpenVINO | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | cần điền | chưa chạy |

Đánh giá event-level bổ sung:

| Kịch bản | Số lượt ground truth | Đúng | Bỏ sót | False alarm | Recall event | Trạng thái |
|---|---:|---:|---:|---:|---:|---|
| Đủ PPE | cần điền | cần điền | cần điền | cần điền | cần điền | chưa chạy |
| Thiếu mũ/áo | cần điền | cần điền | cần điền | cần điền | cần điền | chưa chạy |
| Che khuất/ngược sáng | cần điền | cần điền | cần điền | cần điền | cần điền | chưa chạy |

## 8. Tiêu chí phân tích lỗi

Mỗi false negative/false positive phải được phân loại: box người sai, PPE nhỏ, che khuất, ngược sáng, màu áo gần nền, người đi sát nhau, ID switch, rule/ROI sai hoặc `unknown` bị xử lý sai. Báo cáo cần có ảnh minh họa và không dùng một video duy nhất để tuyên bố độ chính xác.

## 9. Deliverable Giai đoạn 2

- Dataset manifest và license notes.
- Label map và YAML dataset.
- Script kiểm tra dataset.
- Script train/evaluate/inference CPU.
- Checkpoint/model export nếu máy chạy được.
- Bảng benchmark có số đo thật hoặc đánh dấu “chưa chạy”.
- Một video demo tái lập và mô tả cấu hình máy.
