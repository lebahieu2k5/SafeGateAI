# Hướng dẫn inbox

## Cấu trúc

```text
data/inbox/
  train_pool/   # ảnh + nhãn để train
  gold/         # ảnh + nhãn do người duyệt, không train
  video_test/   # video và answers.csv tùy chọn
  inbox_config.yaml
```

Tên frame nên giữ group nguồn, ví dụ:

```text
cam1_vid03__frame0042.jpg
cam1_vid03__frame0042.txt
```

Ảnh cùng video phải cùng group. Không đặt ảnh chưa gán nhãn vào train_pool trừ khi khai báo ảnh nền hợp lệ trong cấu hình.

## Lệnh duy nhất

```powershell
.\.venv\Scripts\python.exe scripts/auto_pipeline.py --mode auto
```

Tuỳ chọn:

```text
--dry-run       chỉ xem kế hoạch
--force         tiếp tục qua cổng chất lượng, có cảnh báo
--clean-derived dọn ppe, splits và kaggle_package của lần chạy. Pipeline kiểm tra đường dẫn trước khi dọn.
--stage/--resume-from đã được khai báo trong CLI và đang chờ triển khai.
```

## License

Khai báo `source`, `url`, `license`, `permission` trong `inbox_config.yaml`. Người vận hành kiểm tra quyền sử dụng trước khi chia sẻ. Cổng tự động đọc license hiện nằm trong [BLOCKERS.md](BLOCKERS.md).
