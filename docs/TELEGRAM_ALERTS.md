> Bản ghi MP3 chỉ có trên máy phát triển. Xem [cách thêm tệp trên máy mới](../web/media/audio/README.md).

# Camera realtime: loa và Telegram

## Loa

**MP3 người dùng (mới nhất):** đã nối 12 file ở `web/media/audio/`, ưu tiên đúng tổ hợp; thiếu file tổ hợp thì phát lần lượt file đơn. Nút **Nghe thử âm thanh cảnh báo** phát file gloves không cần camera. Player chỉ một chuỗi tại một thời điểm, cooldown theo track/PPE giữ nguyên, cancel khi reset/tắt. File lỗi báo rõ và fallback giọng local nếu có; không cloud. Chưa nghe/kiểm codec các file thật hoặc nghiệm thu loa vật lý. Xem README thư mục audio.

Kiểm sau tích hợp MP3: **249 Python pass, 20 JS pass**, Ruff và JS syntax/diff check pass; warning Starlette cũ. Test gồm mapping tổ hợp, phát tuần tự, cancel, chống replay, play rejection/fallback một lần và phục vụ audio qua FastAPI với fixture. Không coi fixture static test là nghe/giải mã 12 MP3 thật.

**Cập nhật mới nhất:** hỗ trợ giọng Việt **hoặc Anh** local, ưu tiên Việt rồi Anh. Thêm nút **Nghe thử giọng Việt / Anh**, không cần camera để thử. Tiếng Anh đọc ví dụ “Warning. Person is missing gloves and boots.” Không tải model TTS hoặc gọi cloud AI; chỉ dùng voice browser báo `localService=true`. Nếu không có cả hai vẫn beep, không hứa giọng AI neural hoặc tự cài voice. Các đoạn phía dưới mô tả bản Việt trước đây; điều kiện chỉ có giọng Việt đã được mở rộng sang Việt/Anh. Kiểm cuối: **244 Python pass, 17 JS pass**, JS syntax/diff check pass; chưa nghe thử loa vật lý.

Web có nút **Bật loa cảnh báo PPE**, phải bấm để browser cấp quyền phát âm thanh. Cập nhật giọng nói: Web Speech API chọn giọng `vi`/`vi-VN` với `localService=true`, đọc ví dụ **“Cảnh báo. Đối tượng thiếu áo bảo hộ và găng tay.”** Tên PPE được whitelist, không đọc tên người hoặc dữ liệu tùy ý. Nếu không có giọng Việt cục bộ thì dùng beep dự phòng và hiển thị thông báo, không dùng remote voice hoặc dịch vụ TTS ngoài. Danh sách voice được kiểm lại khi cảnh báo nên có thể nhận giọng được browser nạp trễ.

Chỉ camera đang nhận diện, track có trạng thái missing sau voting mới phát. Cùng phiên/track/tổ hợp thiếu: tối đa một câu/30 giây; toàn trang tối đa một câu/5 giây. Không phát mỗi repaint, không xếp thêm câu khi synth đang speaking/pending. Tắt loa, reset/đổi nguồn/dừng nhận diện sẽ cancel speech đang đọc. Không đổi detector/Telegram/cooldown ảnh.

Nếu chỉ nghe beep, kiểm tra Windows Settings → Time & language → Speech/Language & region và cài giọng đọc tiếng Việt nếu phiên bản Windows hỗ trợ, rồi mở lại Chrome. Không phải mọi bộ ngôn ngữ Windows đều có TTS tiếng Việt hoặc được Chrome công bố là local; khi không có, phần mềm không thể bảo đảm giọng Việt offline. Không cấp quyền microphone. Âm lượng phụ thuộc loa/volume Windows; chưa nghiệm thu âm thanh vật lý.

## Telegram — tắt mặc định

Tạo bot bằng BotFather chính thức, mở bot và bấm Start; dùng numeric chat ID của chat được phép. Không gửi token vào hội thoại, source, Git hoặc chụp màn hình. Gán token bằng prompt ẩn trong PowerShell để tránh lưu giá trị trong command history:

```powershell
$secret = Read-Host 'Telegram bot token' -AsSecureString
$credential = New-Object System.Net.NetworkCredential('', $secret)
$env:SAFEGATE_TELEGRAM_TOKEN = $credential.Password
$env:SAFEGATE_TELEGRAM_CHAT_ID = Read-Host 'Numeric chat ID'
$env:SAFEGATE_TELEGRAM_PHOTO_CONSENT = 'YES'
D:\hoc_sau\.venv\Scripts\python.exe D:\hoc_sau\scripts\run_media_web.py --limb-ppe --telegram --port 8766 --config D:\hoc_sau\configs\monitoring.yaml
```

Consent YES cho phép gửi ảnh camera đã cắt/che đầu tới dịch vụ Telegram bên ngoài. Chỉ bật tại nơi có thông báo/được phép và chat đã phê duyệt; che đầu không bảo đảm ẩn danh hoàn toàn (quần áo/bối cảnh còn có thể nhận ra). Sau phiên, gỡ environment variables hoặc đóng terminal. Không bật Telegram nếu không muốn ảnh rời máy. Không kiểm tra/in giá trị credential vào log. Khi không có cờ --telegram không đọc credential/gửi mạng.

## Luồng và chống lặp

- `media_web.detect`: chỉ `camera=true`, sau `WarningTracker` >=5 quan sát hợp lệ. Ảnh tĩnh, video file, export không gửi; không thay logic inference/model.
- Khóa incident = stream UUID + track ID + tập PPE missing đã sắp xếp. Cooldown **300 giây** mỗi khóa; toàn kênh **30 giây** để hạn chế spam khi tracker đổi ID/đổi tab. Unknown tạm thời không reset khóa. Đây là giới hạn tần suất, không bảo đảm mỗi người chỉ một tin mãi mãi; có thể nhắc lại sau 5 phút.
- Queue **4**, worker một thread, HTTP timeout **8 giây**. Submit chỉ đẩy JPEG bytes và bbox vào RAM; crop/che đầu/JPEG encode/send chạy trong worker, không gọi Telegram từ inference. Queue đầy bỏ lượt, không dừng camera. Khi đóng server có thể bỏ tin chờ để ưu tiên shutdown.
- Ảnh chỉ crop người, thu nhỏ tối đa 640, tô đen nửa trên trước gửi. Không lưu ảnh gốc/ảnh tạm ra đĩa. Caption có track ID và tên PPE thiếu, không có bí mật.
- Hash SHA-256 **ảnh sau redaction** để bỏ ảnh giống byte, giữ tối đa 512 hash trong RAM. Incident cache tối đa 512, TTL30 phút. Cache reset khi restart, nên không dedup xuyên restart; không dùng face recognition hoặc nhận dạng người thực.
- Không retry sau lỗi/timeout (Telegram có thể đã nhận tin trước khi timeout). Logs chỉ loại exception, không URL chứa bot token/response body. Trạng thái reservation giữ cooldown dù gửi lỗi, đánh đổi delivery để tránh spam. Không có bảo đảm exactly-once; ảnh khác nhẹ vẫn có hash khác và được kiểm bằng cooldown.

## Kiểm chứng và giới hạn

Full Python **244 pass**, Node **16 pass** sau bổ sung giọng đọc; JS syntax check pass. Ruff/mypy56/Bandit Telegram pass ở lượt Telegram trước, không thay code Python trong lượt giọng đọc. Tests fake network cho cooldown, unknown, consent, crop/che đầu và cùng ảnh chỉ gửi một lần; JS fake AudioContext kiểm repaint không beep lặp, fake speechSynthesis kiểm câu Việt, dùng voice local, không queue và không dùng remote voice. Một warning Starlette cũ còn.

Không gửi Telegram thật, không dùng ảnh người dùng/camera để thử external service, chưa nghiệm thu browser loa vật lý hoặc tốc độ/RAM. Chưa kết nối kênh này vào demo GateEngine/SQLite history; đây là adapter camera media riêng. Chat ID/token và sự đồng ý của người vận hành phải có trước khi dùng thật. Kiểm tra privacy policy và quyền quản lý chat trước triển khai.
