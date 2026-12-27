# Fine-tune găng tay và ủng — 2026-12-16

## Hậu xử lý nhận nhầm — 2026-12-17

Người dùng báo tay trần hiện gloves; media đính kèm không có dữ liệu truy cập được trong lượt này, chưa tái hiện cảnh thật. Đọc code thấy phép ghép max(coverage hai chiều) cho phép hộp khổng lồ phủ anchor nhỏ và nhiều hộp cùng anchor được hiển thị. Bốn test synthetic gloves/boots fail trước sửa. Fix: sau unique owner, bắt ít nhất 30% diện tích detection giao anchor, diện tích detection không quá 4 lần anchor; hộp không đạt giữ unknown, không chuyển missing. Mỗi anchor chỉ giữ hộp mạnh nhất. Không thay checkpoint/ngưỡng người vận hành, không thêm inference hoặc dựa màu da (tránh sai theo màu găng/ánh sáng/da).

Kết quả: full **248 Python pass**, **17 JS pass**, Ruff pass, mypy56 pass; warning Starlette cũ. Chưa benchmark/field accuracy. Hộp sai đúng kích thước/vị trí và confidence cao vẫn có thể qua lọc; temporal voting không chữa lỗi sai ổn định. Cần khung lỗi gốc local để xác nhận/so sánh model, không khẳng định đã sửa tay trần của người dùng. Boots vẫn chỉ là boots, không chứng nhận safety-boots. Không tune liên tục theo cùng validation/gold thiếu độc lập.

Âm thanh cung cấp tại `web/media/audio/`, xem README trong thư mục; chưa có file thật hoặc nối file player nên đặt file chưa tự phát thay speech.

## Nguồn và giới hạn

- Dữ liệu gốc giữ nguyên: `data/raw_videos_2/gan`; YAML ghi `boots`, `gloves` theo ID 0, 1; nguồn Roboflow boots-gloves-vzryc/v2, CC BY 4.0 theo metadata đi kèm. Website trả 403 khi kiểm độc lập.
- 1.034 ảnh train, 124 ảnh valid, tất cả 512×512 và giải mã được. Không có test/gold độc lập. Không có ảnh trùng SHA-256 hoặc source stem Roboflow giữa hai split; điều này không chứng minh độc lập camera/session hoặc không có ảnh gần trùng.
- Nhãn trộn detection và polygon: chuyển 95 polygon train và 2 polygon valid thành bounding box trên staging, không sửa bản gốc. Train: boots 1.558, gloves 1.568; validation: boots 187, gloves 209.
- Seed `data/kaggle_results/ppe_train_yolo26n/best_gloves_boots.pt`, 5.452.165 bytes, SHA-256 `867edd775cc3b0dac7b77c65b50a9acd372c512ba558be137b634f8d1fe5253a`. ZIP CRC hợp lệ. Phân tích pickle không thực thi xác nhận YOLO26n/detect, hai tên lớp và Ultralytics 8.4.242. Local 8.4.60 không được dùng để nạp seed mới.
- Không tự map boots thành safety-boots; không suy luận thiếu găng/ủng khi thiếu vùng quan sát; không tích hợp vào web/gate trong lượt train. Model mũ/áo hiện hành được giữ nguyên.

## Implementation và artifacts

- `scripts/prepare_gloves_boots.py`: kiểm schema, ảnh/nhãn, chuyển polygon, chặn cross-split duplicate hash/stem và output trùng nguồn; không overwrite staging có sẵn; seed checksum; manifest và payload checksum.
- `kaggle/kernel/train_gloves_boots.py`: kernel riêng GPU, kiểm toàn bộ payload/seed, nạp đúng Ultralytics 8.4.242; val baseline, reload seed tránh fusion do validation, giữ nguyên và kiểm mọi tensor trước train; val candidate cùng split. Không tự promote model.
- `tests/test_gloves_boots.py`: 10 tests annotation/path safety/Kaggle payload metadata.
- Staging thực và local run ledger tại `dist/gloves_boots_20261216/`, ngoài Git. Dataset khoảng 71 MB, không chứa inbox/gold/video hoặc model mũ/áo.
- Dataset private: `example-owner/safegate-gloves-boots-seed`; kernel private: `example-owner/safegate-gloves-boots-20261216`. SH17 chính thức được attach theo quy tắc repo nhưng không trộn vào nhãn hai lớp.

## Tham số và lý do

Fine-tune từ seed, không phải resume optimizer của phiên Kaggle cũ. Chọn ảnh 512 theo kích thước dữ liệu, batch 8, AdamW LR 0,0001, cosine LR, freeze 10, tối đa 20 epoch, patience 6, seed 42, mosaic 0,25/close 5, augment nhẹ. Đây là khởi điểm bảo thủ, chưa phải hyperparameters đã chứng minh tối ưu.

Budget training dự kiến 1.100 giây có kiểm sau epoch; worker hard timeout 1.620 giây, pip timeout 120 giây; Kaggle timeout 1.800 giây. Lưu checkpoint có optimizer trước khi trainer strip để phục vụ tiếp tục có kiểm soát. Hard timeout có thể làm thiếu final report; không coi partial output là completion.

Output dự kiến `gloves_boots_results/comparison.json`, `candidate/weights/best.pt`, `resume_with_optimizer.pt`, `checksums.sha256`. Baseline và candidate đo trên cùng validation, báo AP/P/R từng lớp và không coi là gold. Không xuất hoặc thay ONNX serving trước nghiệm thu.

## Kiểm thử và chạy thực tế

- Full pytest sau sửa: **211 passed, 1 Starlette TestClient deprecation warning**. Basetemp riêng `dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_gloves_boots_v2_20261216`.
- Ruff src/scripts/tests và kernel mới: pass. Mypy script staging: pass. Bandit hai tệp mới: một Low B404 cho import subprocess của kernel; subprocess dùng argument list cố định, không shell. Không tuyên bố Bandit hoàn toàn sạch.
- Kaggle authentication theo helper dự án và CLI owned-dataset listing đã thành công; không in credential.
- Version 1 kernel được gửi, dừng trước train vì checksum yêu cầu `dataset-metadata.json` mà Kaggle tiêu thụ khi upload, không mount. Đã sửa payload exclude metadata, thêm regression test; giữ checksum ảnh/nhãn/seed. Log đã che chuỗi nhạy cảm ở `dist/gloves_boots_20261216/kernel_v1_sanitized.log`.
- Dataset version mới ready, kernel **version 2 COMPLETE**. Huấn luyện dừng sớm sau 19 epoch, best epoch 13. Báo cáo ghi thời gian từ bắt đầu train đến hết candidate validation là 286,48 giây, không phải benchmark tốc độ inference.

## Kết quả thực đo phiên version 2

Artifact local: `dist/gloves_boots_20261216/output_v2/gloves_boots_results/`. Đã tải comparison, checksums, args, results CSV, candidate best và resume optimizer bằng downloader có giới hạn; cả năm payload tải xuống đều khớp danh sách checksum. Không tải toàn bộ các file khác được liệt kê, nên không tuyên bố xác minh đầy đủ mọi output cloud.

Checkpoint mới: `candidate/weights/best.pt`, SHA-256 `b02ea93e5c5eeaf977341a67166a1202b3a01d7e5a398a15b0be0ac979a99f52`. Không ghi đè seed hoặc model mũ/áo. Runtime Kaggle thực tế: Python 3.13.16, Torch 2.11.0+cu130, Ultralytics 8.4.242, Tesla T4. Xem kiểm tra CPU bổ sung bên dưới; chưa nghiệm thu accuracy/runtime parity với Kaggle.

Đánh giá baseline và candidate bằng cùng `YOLO.val`, imgsz 512, batch 8, device 0, split val 124 ảnh/396 hộp (187 boots, 209 gloves). Metric từ `comparison.json`; các điểm P/R do evaluator lựa chọn, không phải phép đo tại một ngưỡng ứng dụng cố định.

| Chỉ số | Seed | Fine-tune |
|---|---:|---:|
| mAP50 | 98,0921% | 98,0344% |
| mAP50–95 | 41,1822% | 42,9539% |
| Precision | 96,0058% | 96,9846% |
| Recall | 95,4686% | 95,5317% |
| Boots recall | 95,7219% | 94,7910% |
| Gloves recall | 95,2153% | 96,2724% |
| Boots AP50 | 98,0965% | 98,1353% |
| Gloves AP50 | 98,0877% | 97,9335% |

Kết luận: mAP50–95 tăng 1,7718 điểm phần trăm, precision tăng; recall gloves tăng nhưng boots giảm, AP50 trung bình giảm nhẹ. **Không có cải thiện toàn diện** và không tự promote. Không chạy thêm hyperparameter search trên cùng validation để tránh tối ưu quá mức khi thiếu gold. Seed vẫn là bản dự phòng. Cần kiểm boots localization/annotation và ca khó độc lập trước tích hợp.

## Theo dõi

Từ root dùng `./.venv/Scripts/kaggle.exe kernels status example-owner/safegate-gloves-boots-20261216`. Chỉ tải output vào thư mục mới, qua `scripts/kaggle_output.py` để tránh raw log và giữ giới hạn 2 GB; xác minh ledger/kernel version/checksum trước khi load. Không dùng importer SH17 hiện tại để tự nhận gói riêng này vì schema khác.

Không chạy lại push khi kernel đang RUNNING. Sau completion: đối chiếu baseline/candidate, kiểm mỗi lớp không suy giảm, ghi rõ val không phải test/gold. Nếu không hơn seed thì giữ seed. Sau đó mới xem xét ONNX, benchmark >=5 lượt và fusion theo người cho găng/ủng bằng bằng chứng riêng.

## Tiếp tục nghiệm thu CPU/ONNX — 2026-12-17

- Đọc lại ledger version 2 COMPLETE và kiểm lại checksum năm payload tải về trước khi nạp; không gửi thêm training job hoặc cài package.
- Chạy child process có timeout, `YOLO_AUTOINSTALL=false`, `YOLO_OFFLINE=true`, Torch 2 threads và config/cache riêng dưới `dist/gloves_boots_20261216/cpu_acceptance_20261217/`.
- **Smoke CPU:** runtime local Ultralytics 8.4.60 nạp được cả seed và candidate, đúng names `{0: boots, 1: gloves}`, suy luận một ảnh validation và trả tensor hữu hạn. Bằng chứng `smoke.json`, `smoke_sanitized.log`. Điều này bổ sung kiểm chứng, không sửa version train đã ghi nhận hoặc chứng minh accuracy tương đương Kaggle.
- **ONNX candidate:** copy PT vào thư mục nghiệm thu, gọi `YOLO.export(format='onnx', imgsz=512, opset=17, simplify=False, dynamic=False, device='cpu')`; `onnx.checker.check_model` đạt và ORT 1.26.0 mở bằng CPUExecutionProvider, input `[1,3,512,512]`.
- File `dist/gloves_boots_20261216/cpu_acceptance_20261217/candidate.onnx`, 9.746.761 bytes, SHA-256 `693d2d6fe978e0fa6d492230e7715b730befb568d369d7150c0706a0d193fdb1`. Hồ sơ `onnx_record.json`, log `export_sanitized.log`. Xuất bằng runtime 8.4.60 nên cần đánh giá đầy đủ trước promotion; không thay ONNX serving mũ/áo.
- **PT/ONNX box parity:** lấy 16 ảnh bằng `random.Random(42).sample` từ danh sách validation staging JPG đã sắp xếp; predict cùng `imgsz=512, conf=0.35, iou=0.50, rect=False, device='cpu'`. Ghép một-một cùng lớp bằng `scripts.compare_ppe_models.match` tại IoU >=0,90: PT **45 hộp**, ONNX **45 hộp**, **45/45 ghép được**. `parity_16.json` giữ tên từng ảnh/số hộp; `parity_sanitized.log` giữ output. Không có kết luận tương đương mọi tensor/confidence hoặc toàn validation.
- Regression mới chạy lại: 10 test gloves/boots pass, Ruff ba tệp liên quan pass. Full suite lượt trước 211 pass; không đo coverage mới hoặc benchmark tốc độ trong lượt tiếp tục.
- Quyết định không đổi: giữ seed/candidate riêng vì recall boots của candidate giảm trên validation; chưa gold/event-level acceptance hoặc fusion găng/ủng. ONNX mới là artifact ứng viên đã smoke/parity mẫu, không phải model đã được triển khai.

## Logic quan hệ tùy chọn trên web — 2026-12-17

Theo yêu cầu dùng logic thay vì train no-gloves/no-boots, bổ sung `vision/limb_ppe.py:LimbPPE` và `limb_regions`, bật bằng:

```powershell
D:\hoc_sau\.venv\Scripts\python.exe D:\hoc_sau\scripts\run_media_web.py --limb-ppe --port 8766
```

Không bật mặc định hoặc thay model mũ/áo. `configs/limb_ppe_model.json` ghim ONNX candidate theo size/SHA. Person/vùng cơ thể lấy từ pose hiện có, không yêu cầu model mũ/áo phải có lớp person. Chỉ nhánh media được nối; chưa mở rộng rule/demo gate, SQLite alert hoặc ảnh vi phạm cho găng/ủng.

- Cổ tay/cổ chân cần pose confidence >=0,75; vùng quanh khớp phải nằm trong ảnh, tâm trong box người, kích thước tối thiểu. Bản đầu yêu cầu hai bên; cập nhật một tay bên dưới thay thế điều kiện đó cho gloves, boots vẫn cần hai bên.
- Hộp detector >=0,35 phải giao vùng khớp theo tỷ lệ ít nhất 0,30 và chỉ thuộc một vùng/người; hộp yếu >=0,25 hoặc hộp mơ hồ giữ unknown. Vùng chồng với người khác cũng giữ unknown. Cả hai vùng được gán PPE mới present; vùng đủ điều kiện nhưng thiếu hộp thì missing theo suy luận.
- **Giới hạn:** điểm pose confidence cao không chứng minh bàn tay/bàn chân thật sự không bị vật che. Đây là heuristic quan sát, có thể false missing khi detector bỏ sót, đặc biệt nhóm boots đã giảm recall. Không coi missing là xác nhận pháp lý về PPE hoặc boots là safety-boots. Một hộp phủ cả hai vùng không đủ để tự đánh giá compliant.
- Ảnh tĩnh dùng một quan sát, nhãn giao diện có `(suy luận)`; video/camera dùng cùng voter >=5 quan sát, ratio 60%, unknown không tính là quan sát hợp lệ. API giữ states/regions gloves/boots; UI thêm hộp và bộ đếm; export PNG/WebM có cảnh báo suy luận. Checkbox găng/ủng lọc hộp dương tính, cảnh báo suy luận vẫn được giữ để không che mất cảnh báo theo người.
- `tests/test_limb_ppe.py` kiểm có/không hộp, unknown khi khuất/out-of-frame, hai bên, gán mơ hồ, weak evidence, 5 phiếu và payload media. Test JS kiểm nhãn suy luận. Test ban đầu fail vì module chưa có, sau triển khai full suite **218 pass**, JS **14 pass**, Ruff pass, mypy **53 files pass**, Bandit module limb không báo issue. Một cảnh báo Starlette TestClient cũ còn hiện.
- Smoke model thật: `dist/limb_integration_20261217/smoke.json` và `smoke.log`, một ảnh valid có một người, tất cả states unknown, không hộp; chỉ xác minh wiring/model execution, **không chứng minh đạt recall hoặc missing detection thực địa**. Chưa browser trực tiếp/webcam hoặc benchmark ba model; thêm detector sẽ tăng CPU, chưa có số đo.

### Sửa trường hợp giơ một tay — 2026-12-17

Ảnh người dùng cho thấy giơ hai tay có cảnh báo nhưng một tay thì không. Root cause: `limb_regions` loại cả hai vùng nếu chỉ một cổ tay đạt điều kiện; `LimbPPE.predictions` cũng bắt buộc đúng hai anchor. Ba regression mới fail trước sửa (giữ một wrist, thiếu găng một tay, phiếu stream một tay).

Sửa tối thiểu, không thêm model/inference hoặc hạ confidence: gloves được giữ một vùng hợp lệ; nếu vùng đó không có găng và không weak/ambiguous/occluded thì missing theo suy luận. Nếu một tay nhìn thấy có găng, trả unknown vì không thấy tay còn lại. Hai tay đủ găng vẫn present, một trong hai tay thiếu vẫn missing. Boots giữ chính sách hai chân cũ.

Test pose cũ được sửa kỳ vọng từ bỏ cả hai cổ tay thành giữ đúng một cổ tay; đây là thay đổi đặc tả được yêu cầu, không phải thay fixture để che regression. Thêm test bảo vệ single gloved hand không bị coi là đầy đủ. Video vẫn >=5 phiếu hợp lệ; weak detection/người chồng lấn/out-of-frame vẫn unknown.

Full pytest **222 pass**, Node **14 pass**, Ruff pass, mypy **53 files pass**; cảnh báo Starlette cũ còn. Chưa tái chạy webcam vật lý trên ảnh người dùng nên chưa khẳng định mọi trường hợp một tay đều nhận được: nếu pose không thấy cổ tay/không đạt ngưỡng vẫn unknown. Server không có auto-reload; dừng đúng phiên cũ bằng Ctrl+C rồi chạy lại cùng lệnh `--limb-ppe --port 8766` để áp dụng. Không tự dừng tiến trình đang dùng camera của người vận hành.

### Sửa tương tự cho một chân — 2026-12-17

Theo yêu cầu tiếp theo, bỏ điều kiện hai cổ chân cho boots và dùng chung quy tắc partial-limb với gloves. Một cổ chân hợp lệ nhưng không có hộp boots có thể missing theo suy luận; một chân có boots và chân kia không quan sát được vẫn unknown, không tự coi đủ cả đôi. Hai vùng có boots vẫn present, hai vùng mà thiếu một hộp vẫn missing. Không có vùng hợp lệ, vùng ngoài ảnh, hộp yếu/mơ hồ hoặc chồng người vẫn unknown. Không suy ra boots có chứng nhận safety-boots.

Giữ nguyên confidence pose/detector, kích thước vùng, model, số lượt inference và voter; không có tuyên bố tăng tốc hoặc accuracy mới. Bốn regression fail trước sửa: hai phía cổ chân đơn lẻ, single-foot missing và stream voting. Bổ sung bảy ca test (có tham số), gồm một chân mang boots không được full compliance, weak evidence, hai chân, ambiguity, đủ 5 phiếu và xóa cảnh báo khi vùng không còn quan sát. Test pose cũ đổi kỳ vọng giữ cổ chân còn hợp lệ thay vì loại cả đôi, đúng đặc tả mới.

Chưa nghiệm thu camera vật lý một chân; cần restart đúng server để áp dụng. Chân/cổ chân không rõ pose hoặc sát mép ảnh vẫn unknown; đây là biện pháp tránh báo thiếu từ phần cơ thể không thấy được.

Xác minh sau sửa: `python -m pytest --timeout=30 --basetemp dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_single_boot_full_20261217` qua venv dự án: **229 pass**, một cảnh báo Starlette. Node trên sáu tệp `.test.cjs`: **14 pass**. Ruff src/scripts/tests pass, mypy src/scripts **53 files pass**, Bandit module limb pass. Không chạy benchmark/camera hoặc train lại.
