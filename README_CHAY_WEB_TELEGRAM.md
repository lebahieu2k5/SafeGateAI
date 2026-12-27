> Ví dụ dưới đây giả sử bạn có đủ mô hình, đã thêm âm thanh và dùng cổng 8766. Hãy thay đường dẫn dự án theo máy của bạn. Xem [cài đặt cơ bản](README.md).

# Cách chạy SafeGate AI — Web 8766, Telegram và loa

Các lệnh dưới đây dùng **PowerShell** trên máy có dự án tại `D:\hoc_sau` và môi trường `.venv` đã cài sẵn. Không cần kích hoạt venv vì lệnh chỉ rõ Python của dự án.

## 1. Chạy nhanh chỉ web và loa, không Telegram

```powershell
Set-Location 'D:\hoc_sau'
D:\hoc_sau\.venv\Scripts\python.exe D:\hoc_sau\scripts\run_media_web.py --limb-ppe --port 8766 --config D:\hoc_sau\configs\monitoring.yaml
```

Mở **http://127.0.0.1:8766/** → bật camera → bắt đầu nhận diện → bấm **Bật loa cảnh báo PPE** nếu muốn nghe cảnh báo.

## 2. Chuẩn bị Telegram lần đầu

1. Tạo bot với **@BotFather** chính thức bằng `/newbot`.
2. Giữ kín token. Nếu token từng xuất hiện trong ảnh hoặc hội thoại, dùng `/revoke` trong BotFather để thu hồi, rồi lấy token mới.
3. Mở cuộc trò chuyện với **bot vừa tạo**, không phải BotFather; bấm **Start** rồi gửi `Xin chào SafeGate`.
4. Không ghi token thật vào README, source, Git hoặc chụp màn hình terminal chứa secret.

## 3. Nhập token an toàn trong PowerShell

Mở terminal PowerShell trong VS Code, chạy:

```powershell
Set-Location 'D:\hoc_sau'
$secret = Read-Host 'Nhập token Telegram MỚI' -AsSecureString
$credential = New-Object System.Net.NetworkCredential('', $secret)
$env:SAFEGATE_TELEGRAM_TOKEN = $credential.Password
```

Khi hiện lời nhắc, dán token trực tiếp **không có dấu nháy**, rồi Enter. Nội dung nhập được che; không in biến token để kiểm tra.

**Thực hiện tất cả các bước tiếp theo trong cùng terminal này.** Nếu dán cả khối lệnh không thuận tiện, chạy từng dòng theo thứ tự.

## 4. Lấy chat ID nếu chưa biết

Đảm bảo đã bấm Start và gửi tin nhắn tới bot, sau đó chạy:

```powershell
try {
    $updates = Invoke-RestMethod `
        -Uri ("https://api.telegram.org/bot" + $env:SAFEGATE_TELEGRAM_TOKEN + "/getUpdates") `
        -Method Get

    $updates.result |
        ForEach-Object { $_.message.chat } |
        Where-Object { $null -ne $_ } |
        Select-Object id, type, first_name, title -Unique
}
catch {
    Write-Host 'Không lấy được chat ID. Kiểm tra token và mạng; không chia sẻ lỗi thô vì có thể chứa token.'
}
```

Số ở cột **id** là chat ID. Nếu có nhiều chat, chọn đúng chat được phép nhận ảnh. Chat nhóm thường có ID âm. Nếu không có dòng nào, gửi thêm một tin nhắn cho bot rồi thử lại; bot đang dùng webhook hoặc có ứng dụng khác lấy updates có thể cần xử lý riêng, không tự xóa webhook khi chưa rõ.

## 5. Nhập chat ID và đồng ý gửi ảnh

```powershell
$env:SAFEGATE_TELEGRAM_CHAT_ID = Read-Host 'Nhập chat ID dạng số'
```

Nhập số chat ID **không có dấu nháy**, rồi Enter.

Chỉ chạy lệnh sau nếu bạn có quyền gửi ảnh camera tới Telegram:

```powershell
$env:SAFEGATE_TELEGRAM_PHOTO_CONSENT = 'YES'
```

Ảnh được cắt theo người và che đen nửa trên trước khi gửi ra Telegram. Điều này không bảo đảm ẩn danh hoàn toàn; quần áo/bối cảnh vẫn có thể nhận ra. Không bật tại nơi chưa được phép ghi/gửi ảnh.

## 6. Kiểm tra đã nhập đủ cấu hình — không hiện secret

```powershell
Write-Host 'Có token:' (-not [string]::IsNullOrWhiteSpace($env:SAFEGATE_TELEGRAM_TOKEN))
Write-Host 'Có chat ID:' (-not [string]::IsNullOrWhiteSpace($env:SAFEGATE_TELEGRAM_CHAT_ID))
Write-Host 'Cho phép gửi ảnh:' ($env:SAFEGATE_TELEGRAM_PHOTO_CONSENT -eq 'YES')
```

Cả ba cần hiện **True**. Chỉ xác nhận biến có dữ liệu, chưa chứng minh token/chat ID hợp lệ hoặc bot gửi được tin.

## 7. Chạy web và Telegram

Nếu web cũ đang dùng cổng 8766, nhấn **Ctrl+C trong terminal của phiên web cũ** trước. Không đóng terminal vừa nhập cấu hình.

Chạy trong terminal đã có token/chat ID/consent:

```powershell
D:\hoc_sau\.venv\Scripts\python.exe D:\hoc_sau\scripts\run_media_web.py --limb-ppe --telegram --port 8766 --config D:\hoc_sau\configs\monitoring.yaml
```

Mở **http://127.0.0.1:8766/** → bật camera → cấp quyền camera → bắt đầu nhận diện.

- Telegram chỉ nhận cảnh báo **camera trực tiếp** sau đủ quan sát, không gửi từ ảnh tĩnh/video file/export.
- Cùng phiên/track/nhóm thiếu: nhắc lại tối đa sau mỗi **5 phút**; toàn kênh tối đa **một tin mỗi 30 giây**. Ảnh đã che trùng byte cũng được lọc.
- Không retry tự động khi gửi lỗi/timeout để hạn chế gửi trùng. Chống lặp nằm trong RAM và reset khi khởi động lại server; không bảo đảm exactly-once.
- Telegram thật chỉ được xác nhận khi bot gửi được tin đến đúng chat. Không cần gửi token hoặc ảnh riêng tư để nhờ kiểm tra.

## 8. Bật loa đọc PPE đang thiếu

**Bản mới:** ưu tiên giọng Việt local, nếu không có thì dùng giọng Anh local. Sau Ctrl+F5, bấm **Nghe thử giọng Việt / Anh** để thử ngay cả khi camera tắt; ví dụ tiếng Anh “Warning. Person is missing gloves and boots.” Nếu không có voice local phù hợp vẫn dùng beep, không có dịch vụ AI bên ngoài hoặc tự tải voice. Các hướng dẫn giọng Việt dưới đây cũng áp dụng tương tự cho giọng Anh.

Bấm **Bật loa cảnh báo PPE** ở cột bên phải, dưới nút bắt đầu/dừng nhận diện. Không phải nút quyền camera của Chrome, không cần microphone.

Khi có giọng Việt cục bộ do browser hỗ trợ, loa đọc ví dụ: **“Cảnh báo. Đối tượng thiếu áo bảo hộ và găng tay.”** Nếu chưa có giọng Việt local, phần mềm thông báo và dùng beep dự phòng. Bật âm lượng Windows và kiểm tra tab không bị mute.

Cùng phiên/track/nhóm thiếu: tối đa một câu mỗi 30 giây, toàn trang cách ít nhất 5 giây; không đọc chồng câu. Sau khi cập nhật code, nhấn **Ctrl+F5** để tải JavaScript mới. Tải lại trang có thể cần bấm bật loa lại.

## 9. Các lần chạy sau

- **Không cần tạo lại token** nếu token còn hiệu lực.
- Dừng web bằng Ctrl+C rồi chạy lại trong **cùng terminal**: biến môi trường vẫn còn, chỉ cần chạy lệnh mục 7.
- Đóng terminal/mở terminal mới hoặc restart máy: cách cấu hình này **không lưu lâu dài**; nhập lại token, chat ID và consent ở mục 3/5. Chat ID đã biết có thể dùng lại, không cần getUpdates mỗi lần.
- Token được thu hồi thì phải nhập token mới. Không lưu token trực tiếp vào file lệnh hoặc README để tự động hóa.

## 10. Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| `Set SAFEGATE_TELEGRAM_PHOTO_CONSENT=YES ...` | Chưa đồng ý gửi ảnh trong terminal đang chạy; xem mục 5 |
| `Có token: False` / `Có chat ID: False` | Chưa nhập biến trong terminal hiện tại, xem mục 3/5 |
| Token/chat ID format invalid | Kiểm tra không kèm nháy/khoảng trắng, token mới đúng bot và chat ID dạng số |
| Cổng 8766 không mở được | Dừng đúng server cũ bằng Ctrl+C rồi chạy lại |
| Chưa nhận Telegram | Kiểm tra Start bot, đúng chat, camera có missing đủ quan sát, mạng và thời gian chờ chống lặp |
| `Telegram photo failed (...)` | Chỉ chia sẻ tên loại lỗi, không URL/log thô có token; lỗi không tự retry |
| `Unable to automatically guess model task` | Cảnh báo model task; không phải nguyên nhân lỗi consent. Xem các dòng cuối để biết server có khởi động hay đã dừng |
| Chỉ nghe beep | Chưa có voice tiếng Việt local mà browser nhận được; xem mục 8 |

## 11. Tắt và dọn biến bí mật

Dừng server bằng **Ctrl+C**, rồi chạy:

```powershell
Remove-Item Env:\SAFEGATE_TELEGRAM_TOKEN -ErrorAction SilentlyContinue
Remove-Item Env:\SAFEGATE_TELEGRAM_CHAT_ID -ErrorAction SilentlyContinue
Remove-Item Env:\SAFEGATE_TELEGRAM_PHOTO_CONSENT -ErrorAction SilentlyContinue
Remove-Variable secret, credential, updates -ErrorAction SilentlyContinue
```

## Tài liệu chi tiết

- [Telegram và loa](docs/TELEGRAM_ALERTS.md)
- [Ngưỡng, ROI, nhãn và dashboard](docs/MONITORING_CONFIG.md)

README chỉ hướng dẫn thao tác; không lưu credential, không tự gửi tin hoặc khởi động server khi mở file.
