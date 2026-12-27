import sys
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from safegate.core.gate import GateEvent
from safegate.core.geometry import Box, Point
from safegate.core.ppe import Detection
from safegate.core.rules import RuleDecision
from safegate.storage.evidence import EvidenceStore
from safegate.storage.violation_photos import ViolationPhotos
from safegate.vision import pipeline as vision
from safegate.vision.detector import PersonDetection
from safegate.vision.tracker import Track
from scripts import import_results, run_demo

SYNTHETIC = "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO"


@pytest.mark.parametrize("box", [Box(100, 0, 110, 10), Box(float("nan"), 0, 10, 10)])
def test_photo_queue_skips_people_without_a_usable_crop(tmp_path, box):
    photos = ViolationPhotos(tmp_path / SYNTHETIC)
    detection = PersonDetection(box, 1, ())
    track = Track(1, detection, box.bottom_center)
    decision = RuleDecision(("hardhat",), "warning", True)
    photos.submit(np.zeros((20, 20, 3), np.uint8), track, GateEvent(1, "entering", decision))
    assert photos.queue.empty()


def test_photo_worker_preserves_existing_files_at_limit(tmp_path, monkeypatch):
    root = tmp_path / SYNTHETIC
    root.mkdir()
    existing = root / "existing.jpg"
    existing.write_bytes(b"synthetic marker")
    monkeypatch.setattr("safegate.storage.violation_photos.MAX_PHOTOS", 1)
    with ViolationPhotos(root) as photos:
        photos.queue.put_nowait((np.zeros((20, 20, 3), np.uint8), 1, "no_vest"))
    assert list(root.iterdir()) == [existing]
    assert existing.read_bytes() == b"synthetic marker"


@pytest.mark.parametrize(("required", "ppe", "expected"), [
    (("hardhat", "safety-vest"), (), "no_hardhat+no_vest"),
    (("hardhat", "safety-vest"), ("hardhat",), "no_vest"),
    (("hardhat", "safety-vest"), ("safety-vest",), "no_hardhat"),
    (("hardhat", "safety-vest"), ("hardhat", "safety-vest"), None),
    (("gloves",), (), None),
])
def test_gate_saves_one_obscured_crop_for_accepted_ppe_alert(
    tmp_path, monkeypatch, required, ppe, expected,
):
    root = tmp_path / SYNTHETIC
    frame = np.full((360, 640, 3), 180, np.uint8)
    capture = SimpleNamespace(isOpened=lambda: True,
                              read=lambda: (True, frame.copy()), release=lambda: None)
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: capture)
    feet = iter([180, 190, 200, 205, 240, 255, 270, 185, 260])

    def detect(_):
        foot = next(feet)
        head = Box(220, foot - 130, 260, foot - 105)
        vest = Box(215, foot - 100, 265, foot - 60)
        boxes = {"hardhat": head, "safety-vest": vest}
        detections = (Detection("head", head, .9), *(Detection(p, boxes[p], .9) for p in ppe))
        return [PersonDetection(Box(200, foot - 140, 280, foot), .9, detections)]

    demo = vision.DemoPipeline("fixture", None, list(required),
                               (Point(400, 700), Point(1500, 700)), database=None, sound=False)
    monkeypatch.setattr(demo.detector, "predict", detect)
    with ViolationPhotos(root) as photos:
        demo.on_violation = photos.submit
        assert demo.run(display=False, max_frames=9) == 9
    files = list(root.glob("*.jpg"))
    if expected is None:
        assert files == []
        return
    photo, = files
    assert expected in photo.name
    saved = cv2.imread(str(photo))
    assert saved.shape == (140, 80, 3)
    assert np.max(saved[:60]) == 0
    assert np.mean(saved[85:110]) > 80


def test_photo_write_error_leaves_no_jpeg(tmp_path, monkeypatch, caplog):
    root = tmp_path / SYNTHETIC

    def fail(*_):
        raise OSError("mocked disk failure")

    monkeypatch.setattr(EvidenceStore, "save_frame", fail)
    with ViolationPhotos(root) as photos:
        photos.queue.put_nowait((np.zeros((20, 20, 3), np.uint8), 1, "no_vest"))
    assert "Không lưu được ảnh" in caplog.text
    assert list(root.iterdir()) == []


def test_cli_refuses_unverified_photo_model_before_loading(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_demo.py", "--save-violations",
                                     "--model", "data/kaggle_results/ppe_train/best.pt"])
    monkeypatch.setattr(run_demo, "DemoPipeline", lambda *a, **kw: pytest.fail("Model was loaded"))
    assert run_demo.main() == 2


def test_cli_photo_model_checks_ledger_and_required_labels(tmp_path, monkeypatch):
    home = tmp_path / SYNTHETIC
    package = home / "data/cloud_results/sample/safegate-results"
    weights = package / "E1/best.pt"
    weights.parent.mkdir(parents=True)
    weights.write_bytes(b"synthetic placeholder")
    monkeypatch.setattr(run_demo, "ROOT", home)

    manifest = {"classes": ["person", "head", "hardhat", "safety-vest"], "synthetic": False}

    def verify(source, root, run_id):
        assert (source, root, run_id) == (package, home, "sample")
        return manifest

    monkeypatch.setattr(import_results, "verify_run", verify)
    assert run_demo._photo_model(str(weights)) == str(weights)
    manifest["classes"].remove("head")
    with pytest.raises(ValueError, match="person, head"):
        run_demo._photo_model(str(weights))


def test_yolo26n_default_requires_matching_hash_and_completed_run(tmp_path, monkeypatch):
    import json
    from hashlib import sha256

    name = "data/cloud_results/123456abcdef/safegate-results/E3/best.onnx"
    model = tmp_path / name
    model.parent.mkdir(parents=True)
    model.write_bytes(b"candidate")
    config = tmp_path / "configs/media_web_model.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"file": name, "bytes": 9, "sha256": sha256(b"candidate").hexdigest()}))
    manifest = {"synthetic": False, "smoke": True, "classes": ["person", "head", "hardhat", "safety-vest"],
                "results": {"E3": {"completed": True}}}
    monkeypatch.setattr(import_results, "verify_run", lambda *_: manifest)
    with pytest.raises(ValueError, match="huấn luyện hoàn tất"):
        run_demo.default_model(tmp_path)
    manifest["smoke"] = False
    assert run_demo.default_model(tmp_path) == model
    manifest["legacy_ppe"] = "example-owner/test-t2"
    manifest["classes"] = ["hardhat", "safety-vest"]
    assert run_demo.default_model(tmp_path) == model
    with pytest.raises(ValueError, match="person, head"):
        run_demo._photo_model(str(model), root=tmp_path)


def test_local_yolo26n_preview_requires_reviewed_export(tmp_path):
    import json
    from hashlib import sha256

    name = "data/kaggle_results/ppe_train_yl26n/best.onnx"
    model = tmp_path / name
    model.parent.mkdir(parents=True)
    model.write_bytes(b"candidate")
    config = tmp_path / "configs/media_web_model.json"
    config.parent.mkdir()
    record = {"scope": "local-yolo26n-preview", "file": name,
              "bytes": 9, "sha256": sha256(b"candidate").hexdigest()}
    config.write_text(json.dumps(record))
    assert run_demo.default_model(tmp_path) == model
    model.write_bytes(b"different")
    with pytest.raises(ValueError, match="SHA-256"):
        run_demo.default_model(tmp_path)
