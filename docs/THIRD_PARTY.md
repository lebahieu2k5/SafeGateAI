# Third-party và license

- **Ultralytics:** sẽ được cài tùy chọn cho huấn luyện/suy luận. Cần kiểm tra AGPL-3.0 và điều kiện thương mại trước khi dùng ngoài bài tập. Chưa cài trong vòng này.
- **OpenCV:** `opencv-python 5.0.0.93`, Apache 2.0, dùng cho video/camera. [OpenCV Python](https://github.com/opencv/opencv-python)
- **Dataset:** không tải dataset mới trong đợt này. `data/raw_videos/README.dataset.txt` ghi CC BY 4.0 cho bộ cục bộ có sẵn. Mapping và điều kiện sử dụng theo trường hợp chưa được rà xong. Giữ ngoài Git. [Khảo sát dữ liệu](datasets_survey.md)
- **Hugging Face model candidates:** metadata/license tags của từng model được ghi ở `docs/pretrained_survey.md`; chưa tải và chưa coi license tag là đủ để sử dụng.
- **Kaggle model candidate:** số liệu của `luiscrmartins/yolo11n-trained-ppe-model` là tác giả công bố, chưa kiểm chứng; license artifact chưa xác minh nên chưa dùng.

## Huấn luyện SH17

- Ultralytics `8.4.60`, AGPL-3.0, dùng cho train và export. Các trọng số khởi tạo YOLO11n/s lấy từ nguồn Ultralytics trong kernel khi chạy thật. [PyPI](https://pypi.org/project/ultralytics/8.4.60/) · [Điều khoản Ultralytics](https://www.ultralytics.com/license)
- SH17 do tác giả phát hành theo CC BY-NC-SA 4.0. Đọc điều kiện về ảnh Pexels, ghi công, phạm vi nghiên cứu/giáo dục, điều kiện dùng và phân phối trước khi sử dụng. Attach từ Kaggle trong phiên GPU. [Nguồn tác giả](https://github.com/ahmadmughees/SH17dataset) · [Pexels](https://www.pexels.com/license/)
- Kaggle CLI `2.2.5` và SDK `0.1.38`, Apache 2.0. [Kaggle CLI](https://pypi.org/project/kaggle/2.2.5/) · [Kaggle SDK](https://pypi.org/project/kagglesdk/0.1.38/)
- Máy cục bộ cài Torch `2.9.1` (BSD-3-Clause) cùng torchvision `0.24.1`, ONNX `1.21.0` (Apache 2.0), ONNX Runtime `1.26.0` (MIT) và filelock `4.2.9` (MIT). [PyTorch](https://pypi.org/project/torch/2.9.1/) · [torchvision](https://pypi.org/project/torchvision/0.24.1/) · [ONNX](https://pypi.org/project/onnx/1.21.0/) · [ONNX Runtime](https://pypi.org/project/onnxruntime/1.26.0/) · [filelock](https://pypi.org/project/filelock/4.2.9/)

## Công cụ review và runtime tùy chọn

Phiên bản và giấy phép đọc từ metadata gói trong venv. Các gói thêm trong lượt này tải từ PyPI chính thức. Danh sách gói đầy đủ ở [environment.md](review/environment.md).

| Gói | Phiên bản | Giấy phép | Nguồn |
|---|---|---|---|
| Ruff | 0.17.4 | MIT | [PyPI](https://pypi.org/project/ruff/) |
| mypy | 2.4.1 | MIT | [PyPI](https://pypi.org/project/mypy/) |
| Bandit | 1.9.4 | Apache 2.0 | [PyPI](https://pypi.org/project/bandit/) |
| pip-audit | 2.10.1 | Apache | [PyPI](https://pypi.org/project/pip-audit/) |
| Vulture | 2.16 | MIT | [PyPI](https://pypi.org/project/vulture/) |
| Radon | 6.0.1 | MIT | [PyPI](https://pypi.org/project/radon/) |
| Hypothesis | 6.170.15 | MPL 2.0 | [PyPI](https://pypi.org/project/hypothesis/) |
| pytest-timeout | 2.4.0 | MIT | [PyPI](https://pypi.org/project/pytest-timeout/) |
| pytest-randomly | 5.0.0 | MIT | [PyPI](https://pypi.org/project/pytest-randomly/) |
| pytest-cov | 7.1.0 | MIT | [PyPI](https://pypi.org/project/pytest-cov/) |
| Cosmic Ray | 8.9.0 | MIT | [PyPI](https://pypi.org/project/cosmic-ray/) |
| types-PyYAML | 6.0.12.20261122 | Apache 2.0 | [PyPI](https://pypi.org/project/types-pyYAML/) |
| FastAPI | 0.165.0 | MIT | [PyPI](https://pypi.org/project/fastapi/) |
| HTTPX | 0.28.1 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpx/) |
| Uvicorn | 0.54.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/uvicorn/) |
| Streamlit | 1.67.0 | Apache 2.0 | [PyPI](https://pypi.org/project/streamlit/) |
Model hỗ trợ cảnh báo **YOLO26n-pose**, asset Ultralytics **v8.4.0**, AGPL-3.0. SHA-256 lấy từ digest của bản phát hành chính thức và ghi tại `configs/ppe_pose_model.json`. [Bản phát hành](https://github.com/ultralytics/assets/releases/tag/v8.4.0) · [Giấy phép](https://www.ultralytics.com/license)
