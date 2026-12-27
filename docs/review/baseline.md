# Review baseline

Baseline đo tại `f21af9f`, trước khi sửa. Chạy từ thư mục dự án bằng Python trong `.venv`:

```text
python -m pytest -o addopts='' --basetemp dist/review-pytest --timeout=30 --cov=safegate --cov-branch --cov-report=term-missing --randomly-seed=17
27 passed in 3.72s
TOTAL 527 statements, 118 branches, 81% combined coverage
python -m ruff check src scripts tests dashboard.py notebooks/colab_train.py
All checks passed
python -m mypy src scripts
8 errors in 8 files (checked 37 source files): optional imports and missing PyYAML stubs
python -m mypy --ignore-missing-imports src scripts
Success: no issues found in 37 source files
python -m compileall -q src scripts tests dashboard.py notebooks/colab_train.py
exit 0
```

Tỷ lệ sau đây là `Cover` của pytest-cov, gộp dòng và nhánh. Cấu hình baseline bỏ qua `api/*` và `vision/pipeline.py`. Phép đo cuối bao gồm các module đó.

| Module trong `safegate` | Cover |
|---|---:|
| `__init__` | 100% |
| `alerts` | 75% |
| `core/__init__` | 100% |
| `core/gate` | 94% |
| `core/geometry` | 87% |
| `core/ppe` | 92% |
| `core/rules` | 100% |
| `core/voting` | 86% |
| `pipeline/__init__` | 100% |
| `pipeline/common` | 85% |
| `pipeline/package` | 0% |
| `pipeline/report` | 0% |
| `pipeline/scan` | 100% |
| `pipeline/split` | 100% |
| `pipeline/validate` | 85% |
| `storage/__init__` | 100% |
| `storage/evidence` | 72% |
| `storage/sqlite` | 90% |
| `vision/__init__` | 100% |
| `vision/detector` | 41% |
| `vision/tracker` | 98% |

Venv baseline đã có Bandit, Vulture, Radon, Hypothesis, pytest-timeout, pytest-randomly và pytest-cov. Bản đo ban đầu dùng Ruff bộ luật mặc định. Quét mở rộng riêng báo 214 mục, phần lớn thuộc E501, S101 ở test và import trì hoãn.
