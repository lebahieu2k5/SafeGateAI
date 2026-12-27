# Khảo sát dữ liệu PPE

**Ngày tra cứu:** 2026-11-07 (theo môi trường làm việc)
**Nguyên tắc:** chỉ ghi thông tin lấy từ nguồn đã truy cập; chưa tải dataset nào trong vòng này. Chưa thực hiện lấy mẫu 30 ảnh vì chưa được phép tải và không được tự gửi dữ liệu dự án lên dịch vụ ngoài.

## Bảng ứng viên

| Dataset | Nguồn gốc | Cập nhật/phiên bản | Số ảnh | Lớp/nhãn | Định dạng | License | Phù hợp 5 lớp | Trạng thái |
|---|---|---|---:|---|---|---|---|---|
| SH17 | [Kaggle của tác giả](https://www.kaggle.com/datasets/mugheesahmad/sh17-dataset-for-ppe-detection) | API: `lastUpdated=2024-07-03T23:09:23.513Z`, version 1, Initial release | **8.099 ảnh**, **75.994 instances**, `totalBytes=14.237.350.242` theo Kaggle API | 17 lớp; README và `sh17.yaml` có sai khác tên/thứ tự, xem mục SH17 bên dưới | YOLO labels và VOC labels theo README; `sh17.yaml` dùng file list | `CC BY-NC-SA 4.0`; README yêu cầu tuân thủ Pexels Copyright Notice và chỉ định educational/research/analysis/training ML | Phù hợp tốt cho person/head/helmet/gloves/safety-vest; shoes không đủ chứng minh là safety boots | **Chưa tải; chờ xác nhận bước 1–3** |
| SH17 mirror HF | [Hugging Face API](https://huggingface.co/datasets/fathansanum/SH-17-Dataset) | `lastModified=2025-07-10`, revision SHA trong API | tag `1K<n<10K`, không phải số ảnh chính xác | API không cung cấp class map trong kết quả đã đọc | imagefolder | License không xuất hiện trong API response | Chưa đủ bằng chứng | **Chưa dùng** |
| Pictor-PPE | [Repository ciber-lab](https://github.com/ciber-lab/pictor-ppe) | GitHub API: `pushed_at` cần lấy từ endpoint repo; chưa lấy metadata README/license đầy đủ trong vòng này | Chưa xác minh | Chưa xác minh | Chưa xác minh | GitHub API metadata không xác nhận license | Có thể phù hợp PPE, nhưng thiếu 5 lớp giày/găng cần kiểm tra | **Chưa dùng** |
| CHV PPE | [GitHub search](https://github.com/search?q=CHV+PPE+dataset&type=repositories) | Không xác định repository tác giả/chính thức từ kết quả | Chưa xác minh | Chưa xác minh | Chưa xác minh | Chưa xác minh | Chưa đủ bằng chứng | **Chưa dùng** |
| Roboflow Universe PPE | [Roboflow Universe search](https://universe.roboflow.com/search?q=ppe) | Không xác định dataset cụ thể | Chưa xác minh | Chưa xác minh | Thường có export YOLO nhưng chưa xác minh dataset cụ thể | Trang trả HTTP 403 trong lần truy cập; **chưa xác minh** | Chỉ chọn sau khi có project URL và license rõ | **Chưa dùng** |

## Nhận xét và quyết định

1. SH17 là ứng viên chính để chạy trên Colab/Kaggle vì nguồn tác giả và license đã được API Kaggle hiển thị, nhưng kích thước khoảng 14.1 GB vượt ngưỡng tải tự động. Không tải trong máy local.
2. Dataset công khai thường không đồng thời có đủ `gloves` và `safety-boots`; phải lấy class map thực tế rồi quyết định bỏ lớp, gán nhãn bổ sung hoặc dùng video tự quay.
3. Chưa có bộ nào được phép tuyên bố “đã kiểm tra 30 ảnh” trong vòng này. Chất lượng nhãn, ảnh trùng và quan hệ video-frame: **cần điền sau khi có dữ liệu**.
4. Nguồn Roboflow/Hugging Face không có license rõ ràng trong response đã đọc không được dùng để huấn luyện.

## SH17 — đối chiếu từ nguồn gốc

### Các nguồn đã đọc

| Nguồn | Trạng thái xác minh | Fact chính |
|---|---|---|
| [README repository tác giả](https://raw.githubusercontent.com/ahmadmughees/SH17dataset/master/README.md) | **Đã xác minh** | 8.099 ảnh, 75.994 instances, 17 lớp, YOLO/VOC, license và điều kiện sử dụng |
| [Kaggle API dataset view](https://www.kaggle.com/api/v1/datasets/view/mugheesahmad/sh17-dataset-for-ppe-detection) | **Đã xác minh** | 14.237.350.242 bytes, CC BY-NC-SA 4.0, version 1, class list, 8.099 ảnh, 75.994 instances |
| [GitHub repository](https://github.com/ahmadmughees/SH17dataset) | **Đã xác minh** | repository tác giả `ahmadmughees/SH17dataset`, branch `master`, có `sh17.yaml`, `requirements.txt`, thư mục `data` |
| [arXiv paper](https://arxiv.org/abs/2407.04590) | **Đã xác minh** | bài báo, tác giả Hafiz Mughees Ahmad/Afshin Rahimi, 8.099 ảnh, 75.994 instances, 17 lớp |
| [ScienceDirect DOI](https://doi.org/10.1016/j.jnlssr.2024.09.002) | **Chưa đọc được trong công cụ** | HTTP 403; chỉ ghi citation theo README/arXiv, không lấy thêm số liệu |

### Số ảnh, instances và lớp

Đã xác minh từ README tác giả, Kaggle API và abstract arXiv:

```text
images: 8,099
instances: 75,994
classes: 17
average instances/image: 9.38 (README)
```

Danh sách lớp theo README tác giả, giữ nguyên thứ tự được công bố:

```text
1  Person
2  Head
3  Face
4  Glasses
5  Face-mask-medical
6  Face-guard
7  Ear
8  Earmuffs
9  Hands
10 Gloves
11 Foot
12 Shoes
13 Safety-vest
14 Tools
15 Helmet
16 Medical-suit
17 Safety-suit
```

**Số nhãn theo từng lớp:** chưa có bảng số tuyệt đối trong README/API mà tôi đã đọc. README chỉ liên kết hình `data_distribution.svg`; chưa tải repository/dataset để đọc số trên hình hoặc đếm label. Vì vậy không điền số lớp vào báo cáo.

### Sai khác trong `sh17.yaml`

File chính thức [`sh17.yaml`](https://raw.githubusercontent.com/ahmadmughees/SH17dataset/master/sh17.yaml) công bố thứ tự ID khác README:

```text
0 person
1 ear
2 ear-mufs
3 face
4 face-guard
5 face-mask
6 foot
7 tool
8 glasses
9 gloves
10 helmet
11 hands
12 head
13 medical-suit
14 shoes
15 safety-suit
16 safety-vest
```

Đây là nguồn cần ưu tiên khi giải mã YOLO label vì label dùng class ID. Tuy nhiên tên `ear-mufs`, `face-mask`, `tool` là dạng rút gọn/khác README. Script mapping sau khi được duyệt phải dùng **ID từ `sh17.yaml`**, không suy ra ID từ danh sách README.

### Định dạng và split chính thức

README xác nhận:

- `images`: ảnh.
- `labels`: label YOLO.
- `voc_labels`: label VOC.
- Có `train_files.txt` và `val_files.txt` được mô tả trong README.
- `sh17.yaml` có `train: /path/to/train_files.txt`, `val: /path/to/val_files.txt`, `test:` để trống/comment optional.
- Repository data tree hiện liệt kê script tải Pexels, CSV URL và script cập nhật file list; API tree không liệt kê `train_files.txt`/`val_files.txt` vì chúng thuộc dataset tải từ Kaggle.

**Kết luận:** SH17 có split train/val do tác giả cung cấp hoặc mô tả; **không có test split chính thức được xác minh trong README/YAML**. Không được gọi validation chính thức là test của SafeGate.

### Nguồn ảnh và license/điều kiện

README/Kaggle description nói ảnh được thu thập từ Pexels, sau khi loại duplicate, và dataset phát hành dưới `CC BY-NC-SA 4.0`. README còn yêu cầu:

- Tuân thủ Pexels Copyright Notice.
- Mục đích educational/research/analysis và training machine-learning models.
- Không dùng người nhận diện được theo cách xúc phạm hoặc gây hình ảnh xấu.
- Không bán/redistribute bản sao chưa chỉnh sửa trên nền tảng stock/wallpaper khác.
- Không ngụ ý endorsement hoặc dùng ảnh làm trademark/trade name.

Đây là điều kiện của nguồn cần lưu cùng license dataset. Việc dùng SH17 cho bài tập học thuật cần được ghi nguồn/citation và vẫn phải kiểm tra điều kiện hiện hành của Pexels trước khi tải.

### Điều chưa xác minh

| Mục | Trạng thái |
|---|---|
| Số nhãn tuyệt đối từng lớp | Chưa xác minh; cần đọc distribution/đếm labels sau khi được phép tải |
| Tỷ lệ train/val bằng phần trăm | Chưa xác minh; README/YAML chỉ xác nhận file list, không có số dòng đã kiểm tra |
| Có ảnh/frame cùng video hay không | Chưa xác minh; nguồn mô tả ảnh Pexels, không nói video-frame grouping |
| Duplicate/perceptual duplicate sau tải | Chưa kiểm tra; cần hash ảnh thật |
| Chất lượng qua mẫu ≥30 ảnh | Chưa kiểm tra; chưa tải |
| Test split chính thức | Chưa thấy; YAML để trống và README chỉ nêu train/val |

## Kế hoạch kiểm tra sau khi người dùng chạy/tải trong Colab

```text
download chính thức → checksum → đếm ảnh/nhãn → kiểm tra ảnh hỏng
→ hash trùng → lấy mẫu ≥30 ảnh → thống kê class → ánh xạ 5 lớp
→ chia theo group/video → scripts/check_dataset.py
```
