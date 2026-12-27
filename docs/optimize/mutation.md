# Kiểm tra đột biến có giới hạn

**SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO THỰC NGHIỆM**

Chạy riêng năm biến thể trên bản trích mã trước và sau. Mỗi biến thể có một lần chạy đối chứng với mã gốc đạt trước khi kiểm tra test có thất bại sau đột biến hay không.

| Biến thể | Trước | Sau |
|---|---|---|
| Đảo hướng được phép tại vạch | Test phát hiện | Test phát hiện |
| Lệch một quan sát tại ngưỡng voter | Test phát hiện | Test phát hiện |
| Ngưỡng nâng mức khi thiếu cả hai | Test phát hiện | Test phát hiện |
| Lệch chỉ số cắt khi chia nhóm | Test phát hiện | Test phát hiện |
| Cho phép thiếu nhãn | Test phát hiện | Test phát hiện |

Trong lần thử đầu, biến thể thiếu nhãn sống trên mã hiện hành. Test mới đưa một manifest thiếu nhãn qua cổng và xác minh cổng từ chối. Đợt so sánh dùng cùng bộ test sau khi bổ sung, đo được **5/5** ở cả hai phiên bản. Phạm vi gồm đúng năm biến thể đã chọn.

```powershell
./.venv/Scripts/python.exe docs/optimize/mutation_check.py --source dist/optimize/baseline-checkout/src --label baseline
./.venv/Scripts/python.exe docs/optimize/mutation_check.py --label after
```

Nhật ký từng test nằm trong `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_opt_mutation/`. Các test Hypothesis xác minh giao hộp, đảo hướng vạch, chia nhóm, đổi tọa độ và tính tương đương của voter.
