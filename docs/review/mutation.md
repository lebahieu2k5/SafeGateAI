# Mutation của logic cổng và dataset

Phép đo chọn một thay đổi có chủ đích ở mỗi module. Dùng bản gốc `f21af9f` xuất bằng `git archive` và bản working tree sao chép riêng vào `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_mutation`. Trước mỗi lần đổi, chạy phiên bản đối chứng không sửa. Chạy lại đúng tệp test sau khi thay một biểu thức, rồi khôi phục tệp. Script và log của lần chạy nằm trong thư mục thử nghiệm.

| Module | Thay đổi | Trước | Sau |
|---|---|---|---|
| Gate | Đảo phép so sánh hướng được phép | Bị phát hiện | Bị phát hiện |
| Voting | Đổi điều kiện trước ngưỡng tối thiểu từ `<` sang `<=` | Bị phát hiện | Bị phát hiện |
| Rules | Đổi ngưỡng critical từ `>= 2` thành `> 2` | Bị phát hiện | Bị phát hiện |
| Split | Đổi điều kiện cắt nhóm từ `< cut` thành `<= cut` | Sống | Bị phát hiện |
| Validate | Đổi điều kiện thiếu nhãn từ `missing == 0` thành `missing >= 0` | Sống | Bị phát hiện |

Kết quả của tập được chọn là **3/5 → 5/5**. Nguồn `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_mutation/results.csv` và các tệp `*-mutant.log` trong cùng thư mục. `test_group_split_keeps_all_frames_and_fills_both_splits` và kiểm tra gate thiếu nhãn bắt các đột biến còn sống. Cosmic Ray có trong venv. Điểm ở trên do script thay thế biểu thức và chạy pytest đo trực tiếp.

```powershell
.\.venv\Scripts\python.exe dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_mutation/run.py
```
