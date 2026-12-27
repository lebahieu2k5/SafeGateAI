import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from safegate.pipeline.validate import validate_manifest


def load_auto_pipeline():
    script = Path(__file__).resolve().parents[1] / "scripts/auto_pipeline.py"
    spec = spec_from_file_location("auto_pipeline", script)
    assert spec is not None and spec.loader is not None
    pipeline = module_from_spec(spec)
    spec.loader.exec_module(pipeline)
    return pipeline


def test_synthetic_pipeline_isolates_all_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pipeline = load_auto_pipeline()
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    marker = "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO"
    root = tmp_path / marker
    inbox = root / "inbox"
    inbox.mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", ["auto_pipeline.py", "--inbox", str(inbox), "--force"])

    assert pipeline.main() == 0
    assert list(inbox.iterdir()) == []
    assert not (tmp_path / "dist").exists()
    for name in ("RUN_REPORT_latest.md", "pipeline_validation.txt", "package_manifest.json", "pipeline_state.json"):
        artifacts = list(root.rglob(name))
        assert len(artifacts) == 1
        assert "SYNTHETIC" in artifacts[0].read_text(encoding="utf-8")


def test_pipeline_refuses_cleanup_if_output_is_the_inbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pipeline = load_auto_pipeline()
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    inbox = tmp_path / "data/ppe"
    inbox.mkdir(parents=True)
    calls: list[Path] = []
    monkeypatch.setattr(pipeline.shutil, "rmtree", calls.append)
    monkeypatch.setattr(sys, "argv", ["auto_pipeline.py", "--inbox", str(inbox), "--clean-derived"])

    with pytest.raises(SystemExit, match="2"):
        pipeline.main()
    assert not calls


def test_validation_uses_configured_gate_thresholds(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "path,split,sha256,bytes,label_path,label_count,source,format,imported_at\n"
        "missing.jpg,train_pool,x,1,,0,inbox,unlabeled,now\n",
        encoding="utf-8",
    )
    result = validate_manifest(
        manifest,
        {"validation": {"min_train_images": 0, "min_gold_images": 0}},
        tmp_path / "report.md",
    )
    assert result["gates"]["train_images"]
    assert result["gates"]["gold_images"]
    assert not result["gates"]["missing_labels"]
    assert not result["passed"]


def test_validation_rejects_unknown_class_id(tmp_path: Path) -> None:
    import cv2
    import numpy as np

    image = tmp_path / "image.jpg"
    assert cv2.imwrite(str(image), np.zeros((16, 16, 3), dtype=np.uint8))
    label = tmp_path / "image.txt"
    label.write_text("99 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        f"path,split,sha256,bytes,label_path,label_count,source,format,imported_at\n"
        f"{image},train_pool,x,1,{label},1,inbox,yolo,now\n", encoding="utf-8")
    result = validate_manifest(manifest, {"validation": {"allowed_class_ids": [0, 1]}}, tmp_path / "report.md")
    assert result["corrupt"] == 1


def test_gold_labels_cannot_satisfy_the_training_class_gate(tmp_path: Path) -> None:
    import cv2
    import numpy as np

    image = tmp_path / "image.jpg"
    assert cv2.imwrite(str(image), np.zeros((16, 16, 3), dtype=np.uint8))
    gold = tmp_path / "gold.txt"
    gold.write_text("1 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    train = tmp_path / "train.txt"
    train.write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "path,split,label_path\n"
        f"{image},gold,{gold}\n{image},train_pool,{train}\n",
        encoding="utf-8",
    )
    settings = {"validation": {"allowed_class_ids": [0, 1], "min_train_images": 1,
                               "min_gold_images": 1, "min_labels_per_class": 1}}
    result = validate_manifest(manifest, settings, tmp_path / "report.md")
    assert result["class_counts"] == {0: 1, 1: 1}
    assert not result["passed"]
    assert not result["gates"]["labels_per_class"]

    train.write_text("0 0.5 0.5 0.2 0.2\n1 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    result = validate_manifest(manifest, settings, tmp_path / "report.md")
    assert result["passed"]
