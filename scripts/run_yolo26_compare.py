"""Standalone local still-image comparison for official YOLO26 COCO models."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageDraw, ImageFont, ImageOps
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "web" / "yolo26_compare"
WEIGHTS = {
    "yolo26n": "9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef",
    "yolo26m": "401cea9ab23ad19246ff7744859816bc599f350e93c9dd30367b6f0a0745d0b7",
}
MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 20_000_000
MODEL_CACHE = {}
INFERENCE_LOCK = Lock()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


def get_model(name):
    if name not in MODEL_CACHE:
        path = ROOT / "models" / (name + ".pt")
        if not path.is_file():
            raise HTTPException(503, f"Thiếu tệp {path.name}.")
        digest = sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != WEIGHTS[name]:
            raise HTTPException(503, f"SHA-256 của {path.name} không khớp.")
        import torch
        from ultralytics import YOLO

        torch.set_num_threads(2)
        MODEL_CACHE[name] = YOLO(str(path), task="detect")
    return MODEL_CACHE[name]


def render_image(payload, name):
    try:
        with Image.open(BytesIO(payload), formats=["JPEG", "PNG", "WEBP", "BMP"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "Ảnh vượt giới hạn 20 megapixel.")
            rgb = ImageOps.exif_transpose(image).convert("RGB")
    except Image.DecompressionBombError as exc:
        raise HTTPException(413, "Ảnh quá lớn.") from exc
    except OSError as exc:
        raise HTTPException(415, "Hãy chọn ảnh JPG, PNG, WebP hoặc BMP hợp lệ.") from exc

    with INFERENCE_LOCK:
        model = get_model(name)
        result = model.predict(rgb, imgsz=640, conf=.35, iou=.50, device="cpu", verbose=False)[0]
        rendered = result.plot(pil=True)
    count = len(result.boxes)
    label = f"{name.upper()} | COCO | 640 px | conf 0.35 | {count} boxes"
    font = ImageFont.load_default()
    width = max(rendered.width, int(font.getlength(label)) + 24)
    canvas = Image.new("RGB", (width, rendered.height + 34), "#15233b")
    canvas.paste(rendered, (0, 34))
    ImageDraw.Draw(canvas).text((12, 9), label, font=font, fill="white")
    png = BytesIO()
    canvas.save(png, format="PNG")
    return png.getvalue()


@app.get("/")
def home():
    return FileResponse(ASSETS / "index.html", headers={"Cache-Control": "no-store"})


@app.post("/detect/{name}")
async def detect(name: str, request: Request):
    origin = request.headers.get("origin")
    if origin is not None and origin != f"http://{request.headers.get('host')}":
        raise HTTPException(403, "Hãy mở trang so sánh trên máy này.")
    if name not in WEIGHTS:
        raise HTTPException(404, "Không có mô hình này.")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Tệp vượt giới hạn 15 MB.")
        payload.extend(chunk)
    if not payload:
        raise HTTPException(400, "Hãy chọn một ảnh.")
    png = await run_in_threadpool(render_image, bytes(payload), name)
    return Response(png, media_type="image/png", headers={
        "Cache-Control": "no-store",
        "Content-Disposition": f'inline; filename="{name}-coco.png"',
    })


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8767)
    args = parser.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)
