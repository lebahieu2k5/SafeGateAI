# Phạm vi review

## Lượt phase/optimize

- Lượt 1 đối chiếu chia dữ liệu, giới hạn hình học nhãn, vòng đời SQLite, hộp PPE, tracking, luồng web, ZIP và kết quả cổng. Tái hiện BUG-032–034 bằng hồi quy với mã trước sửa.
- Lượt 2 đọc lại đường gọi của các phần đã đổi. Kiểm tra việc chia lại trên đích có sẵn, đóng/mở lại API và công thức xử lý nhãn. Dùng kết quả vàng và Hypothesis để kiểm tra ưu tiên khi phiếu cân bằng và trạng thái thiếu quan sát. Những chỗ đã kiểm tra trong lượt này chưa phát hiện thêm Critical/High. Điều này chưa thay cuộc rà soát đầy đủ với dữ liệu thật.
- Lượt 3 tập trung vào biên của danh sách SH17, snapshot không ghi được và vòng đời xuất ảnh/video. Test bao gồm danh sách validation rỗng hoặc trùng, hàng đợi ảnh nhận hộp ngoài khung, giới hạn số ảnh, video dừng và lỗi mở codec. Không phát hiện thêm Critical/High trong phạm vi này.
- Các đường gọi chính và phụ thuộc được ghi trong [bản đồ mã](optimize/code_map.md). Phạm vi chưa xác nhận được ghi trong [BLOCKERS](BLOCKERS.md). Các ghi chú lịch sử bên dưới mô tả phiên review trước.

| Module/góc nhìn | Cách kiểm tra | Kết quả |
|---|---|---|
| Geometry, gate, voting và rules | Đọc mã. Test đoạn hữu hạn, phân cực, dead band, hướng đảo, ngưỡng voter, severity, cảnh báo lặp. | BUG-009 và BUG-013 đã sửa. Chưa xác nhận mọi quỹ đạo vòng qua đầu mút vạch, ca làm việc, vùng giao nhau và lượt tái nhập nhiều lần. |
| PPE và detector | Test có head, head bị che, mũ lệch vị trí và hai người chồng hộp. Ultralytics adapter dùng stub. | BUG-010, BUG-017 và BUG-023 đã sửa. Detector/model thật chưa được chạy. |
| Runtime OpenCV | Smoke video, test mất frame, lỗi mở capture, dọn track và vạch trên 640×360. | BUG-012, BUG-015 và BUG-020 đã sửa. Reconnect và tracker nâng cao còn mở. |
| Pipeline dữ liệu | Test archive, kiểm tra split theo nhóm, cổng chất lượng, lọc gold ở input và output cũ, đích synthetic và cleanup. | BUG-011, BUG-014, BUG-018, BUG-019, BUG-021 và BUG-022 đã sửa. Xem BUG-026, BUG-028, BUG-029 cho phần mở. |
| SQLite và cảnh báo | Test ghi/đọc, ghi đa luồng, lọc, cooldown và hồi quy event/alert. | Không tái hiện lỗi High mới trong test ghi SQLite. Chưa kiểm thử đầy đĩa, phục hồi commit, cảnh báo từ xa. |
| Evidence/retention | Đọc adapter, chạy test checksum và retention hiện có. | BUG-025 còn mở. Chưa chứng minh face blur, dry-run hoặc ghi snapshot trong demo. |
| API và dashboard | Test Client gọi health/live, health/ready, events và limit sai. Streamlit AppTest chạy dashboard. | BUG-016 đã sửa. BUG-024 còn mở. Có test cấu hình Docker loopback và loại dữ liệu theo BUG-030. |
| Tĩnh và dependency | Ruff mặc định và mở rộng, mypy theo phạm vi, Bandit, pip-audit, Vulture và Radon. | Chi tiết được ghi ở `docs/review/results.md`. Quét lịch sử tìm một số định dạng secret, chỉ xuất số kết quả. |
| Thuộc tính và đột biến | Hypothesis kiểm tra phần giao trên hai hộp cùng diện tích, đảo chiều đoạn vạch và chia nhóm. Mutation kiểm tra gate, voting, rules, split và validate. | Tỷ lệ của phép thử hữu hạn nằm trong `docs/review/mutation.md`. Dự án dùng intersection-over-area bất đối xứng. |
| Kiểm thử vàng | `tests/integration/test_gate_golden.py` chạy demo với hộp giả định và kiểm tra số event, severity, PPE thiếu và bản ghi alerts. | Tình huống có sẵn kiểm tra đủ đồ, thiếu mũ/áo/cả hai, che tạm, hai người và hướng qua lại. Các ca ảnh bằng chứng, ID switch, reconnect còn thiếu. |
