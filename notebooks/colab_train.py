"""Colab/Kaggle cell-by-cell training script.

Copy each ``# CELL`` block into a notebook cell, or run the file as a normal
Python script after replacing DATA_ROOT with a mounted Drive path.
"""

# CELL 1: install (Colab GPU)
# !pip install -q "ultralytics>=8.3" "PyYAML>=6.0"

# CELL 2: inspect device and versions
# import torch, ultralytics
# print("torch", torch.__version__, "cuda", torch.cuda.is_available())
# print("device", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU")

# CELL 3: dataset must be prepared with scripts/prepare_dataset.py first.
# from pathlib import Path
# DATA_ROOT = Path("/content/drive/MyDrive/safegate/data/ppe")
# assert (DATA_ROOT / "images/train").is_dir()

# CELL 4: train YOLO11 nano and small with resumable checkpoints
# from ultralytics import YOLO
# for model_name in ("yolo11n.pt", "yolo11s.pt"):
#     model = YOLO(model_name)
#     model.train(data="data/ppe.yaml", epochs=80, imgsz=640, batch=-1,
#                 device=0, workers=2, cache=False, patience=15,
#                 project="runs/train", name=model_name.replace(".pt", ""),
#                 save_period=5, resume=False)

# CELL 5: validation, plots and export
# for weights in ("runs/train/yolo11n/weights/best.pt", "runs/train/yolo11s/weights/best.pt"):
#     model = YOLO(weights)
#     metrics = model.val(data="data/ppe.yaml", split="test", imgsz=640,
#                         device=0, plots=True)
#     print(weights, metrics.results_dict)
#     model.export(format="onnx", imgsz=640, opset=12, simplify=False,
#                  dynamic=False, device="cpu")

# CELL 6: persist results to Drive before downloading
# from google.colab import files
# !zip -r safegate_results.zip runs/train runs/detect *.onnx
# files.download("safegate_results.zip")
