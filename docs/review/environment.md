# Môi trường review ngày 2026-11-23

| Hạng mục | Lệnh/nguồn | Quan sát |
|---|---|---|
| Windows | `[System.Environment]::OSVersion.VersionString` | Microsoft Windows NT 10.0.19045.0 |
| CPU | `[System.Environment]::ProcessorCount`, `Get-CimInstance Win32_Processor` | 8 CPU logic. CIM trả Access denied cho tên CPU và số nhân vật lý. |
| RAM | Windows `GlobalMemoryStatusEx` | Tổng 6,352,494,592 byte, còn 648,552,448 byte tại thời điểm đo. |
| Ổ D: | `shutil.disk_usage('D:/')` | Tổng 64,546,140,160 byte, còn 20,940,611,584 byte. |
| Python | `python --version`, `.venv/Scripts/python.exe --version` | Hệ thống và venv đều Python 3.11.5. |
| pip | `python -m pip --version` trong venv | pip 26.3 from D:\hoc_sau\.venv\Lib\site-packages\pip (python 3.11) |
| Git | `git --version`, `git status --short --branch` | git version 2.43.0.windows.1, bắt đầu phase/review-fix tại f21af9f, hiện phase/codex-review. Dataset có sẵn trong data/raw_videos/ ở trạng thái untracked. |
| Vision | `python -m pip show ultralytics torch opencv-python onnxruntime` | OpenCV 5.0.0.93. Venv thiếu Ultralytics, PyTorch và ONNX Runtime. |
| GPU | `Get-CimInstance Win32_VideoController` | Access denied. Không xác minh GPU bằng lệnh này. |
| Mạng | `ping.exe -n 1 -w 2000 pypi.org`, `python -m pip --isolated install --index-url https://pypi.org/simple ...` | Ping nhận phản hồi. Cài PyPI cần quyền mạng ngoài sandbox. |
| Kiểm tra dependency | `python -m pip check` | No broken requirements found. |

## Gói trong venv

Nguồn là kết quả lệnh `.venv/Scripts/python.exe -m pip list --format freeze` sau khi cài công cụ review.

```text
aiohappyeyeballs==2.7.1
aiohttp==3.14.5
aiosignal==1.4.0
altair==6.3.0
annotated-doc==0.0.7
annotated-types==0.8.0
anybadge==1.18.0
anyio==4.16.0
ast_serialize==0.13.1
attrs==26.1.0
bandit==1.9.4
boolean.py==5.0
CacheControl==0.14.4
certifi==2026.10.23
charset-normalizer==3.5.2
click==8.5.1
colorama==0.4.6
cosmic_ray==8.9.0
coverage==7.17.2
cyclonedx-python-lib==11.12.0
decorator==5.3.2
defusedxml==0.7.1
exit-codes==1.3.0
fastapi==0.165.0
filelock==4.2.9
frozenlist==1.8.0
gitdb==4.0.12
GitPython==3.2.1
h11==0.16.0
httpcore==1.0.9
httpx==0.28.1
hypothesis==6.170.15
idna==3.20
iniconfig==2.3.1
itsdangerous==2.2.0
Jinja2==3.1.6
jsonschema==4.26.0
jsonschema-specifications==2025.9.1
librt==0.16.0
license-expression==30.4.4
mando==0.7.1
markdown-it-py==4.2.0
MarkupSafe==3.0.4
mdurl==0.1.2
msgpack==1.2.4
multidict==7.2.1
mypy==2.4.1
mypy_extensions==1.2.0
narwhals==2.29.0
numpy==2.4.6
opencv-python==5.0.0.93
opentelemetry-api==1.45.2
packageurl-python==0.17.6
packaging==26.3
pandas==3.1.1
parso==0.8.7
pathspec==1.1.1
pillow==13.0.0
pip==26.3
pip_api==0.0.35
pip_audit==2.10.1
pip-requirements-parser==32.0.1
platformdirs==4.14.5
pluggy==1.7.0
propcache==0.5.4
protobuf==7.36.2
py-serializable==2.2.0
pyarrow==26.0.1
pydantic==2.14.4
pydantic_core==2.50.5
pydeck==0.9.3
Pygments==2.21.0
pyparsing==3.3.3
pytest==9.2.0
pytest-cov==7.1.0
pytest-randomly==5.0.0
pytest-timeout==2.4.0
python-dateutil==4.0.0
python-multipart==0.0.34
PyYAML==6.0.3
radon==6.0.1
referencing==0.37.0
requests==2.34.2
rich==15.0.0
rpds-py==2026.9.1
ruff==0.17.4
safegate-ai==0.1.0
setuptools==84.2.1
six==1.17.0
smmap==5.0.3
sortedcontainers==2.4.0
SQLAlchemy==2.1.9
starlette==1.10.0
stevedore==5.9.1
streamlit==1.67.0
toml==0.10.2
tomli==2.5.0
tomli_w==1.2.0
types-PyYAML==6.0.12.20261122
typing_extensions==4.16.0
typing-inspection==0.4.5
tzdata==2026.6
urllib3==2.8.0
uvicorn==0.54.0
vulture==2.16
watchdog==7.1.1
websockets==17.4
yarl==1.25.1
yattag==1.16.1
```
