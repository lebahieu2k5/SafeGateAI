# Âm thanh cảnh báo PPE

Bản công khai chỉ chứa trình phát. Đặt bản ghi MP3 mà bạn có quyền sử dụng vào thư mục `web/media/audio/`. Trình phát ưu tiên một tệp cho cả tổ hợp thiếu trang bị, sau đó mới thử các tệp riêng. Danh sách tổ hợp nằm trong `recordedPpeClips` của [app.js](../app.js).


| Tên file đề xuất | Nội dung đọc |
|---|---|
| `missing_helmet.mp3` | Cảnh báo, đối tượng thiếu mũ bảo hộ |
| `missing_vest.mp3` | Cảnh báo, đối tượng thiếu áo bảo hộ |
| `missing_gloves.mp3` | Cảnh báo, đối tượng thiếu găng tay |
| `missing_boots.mp3` | Cảnh báo, đối tượng thiếu ủng |

Ưu tiên MP3, có thể cung cấp WAV nhưng cần đổi cấu hình/code đường dẫn khi tích hợp. Mỗi file khoảng 1–4 giây, âm lượng đồng đều, không có nhạc/đoạn im lặng dài. Chỉ dùng âm thanh tự tạo hoặc có quyền sử dụng/phân phối; nếu dùng AI, ghi công cụ/điều khoản liên quan. Không đưa token, tên người riêng tư hoặc dữ liệu nhạy cảm vào audio.

Thư mục `/assets/audio/` được web phục vụ cục bộ. Ví dụ: `http://127.0.0.1:8766/assets/audio/missing_gloves.mp3`. Không cần upload lên Telegram/cloud hoặc mở cổng Internet. Không tạo file MP3 giả hoặc đổi đuôi file để giả định dạng.
