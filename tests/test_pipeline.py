from pathlib import Path

import pytest

from safegate.pipeline.common import safe_extract_zip
from safegate.pipeline.package import create_kaggle_package
from safegate.pipeline.scan import scan_inbox
from safegate.pipeline.split import split_dataset
from safegate.pipeline.validate import validate_manifest


def test_zip_slip_is_rejected(tmp_path: Path) -> None:
    import zipfile
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("../../escape.txt", "x")
    with pytest.raises(ValueError):
        safe_extract_zip(archive, tmp_path / "out")


def test_quality_gate_rejects_missing_label(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "path,split,sha256,label_path\nimage.jpg,train_pool,digest,\n",
        encoding="utf-8",
    )
    result = validate_manifest(manifest, {}, tmp_path / "report.md", synthetic=True)
    assert result["missing_labels"] == 1
    assert result["gates"]["missing_labels"] is False


def test_scan_validate_split_and_inbox_immutable(tmp_path: Path) -> None:
    import cv2
    import numpy as np
    inbox = tmp_path / "inbox"
    for split in ("train_pool", "gold"):
        (inbox / split).mkdir(parents=True)
    image = np.full((64, 64, 3), 255, dtype=np.uint8)
    before = None
    for index in range(6):
        split = "gold" if index == 5 else "train_pool"
        path = inbox / split / f"cam__{index}.jpg"
        cv2.imwrite(str(path), image)
        (inbox / split / f"cam__{index}.txt").write_text("0 0.5 0.5 0.5 0.5\n", encoding="utf-8")
        before = path.read_bytes()
    manifest = tmp_path / "manifest.csv"
    scan_inbox(inbox, manifest)
    result = validate_manifest(manifest, {"validation": {"min_train_images": 1, "min_gold_images": 1}}, tmp_path / "report.md")
    assert result["corrupt"] == 0
    output = tmp_path / "ppe"
    counts = split_dataset(manifest, output, ratio=0.8)
    assert counts["test"] == 1
    assert before == (inbox / "train_pool/cam__4.jpg").read_bytes()


def test_scan_reads_safe_zip_contents(tmp_path: Path) -> None:
    import zipfile

    import cv2
    import numpy as np

    source = tmp_path / "source"
    (source / "train_pool").mkdir(parents=True)
    (source / "gold").mkdir()
    image = np.zeros((32, 32, 3), dtype=np.uint8)
    image_path = tmp_path / "z__0.jpg"
    cv2.imwrite(str(image_path), image)
    label_path = tmp_path / "z__0.txt"
    label_path.write_text("0 0.5 0.5 0.5 0.5\n", encoding="utf-8")
    archive = source / "train_pool" / "bundle.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.write(image_path, "train_pool/images/z__0.jpg")
        stream.write(label_path, "train_pool/labels/z__0.txt")
    manifest = tmp_path / "manifest.csv"
    result = scan_inbox(source, manifest)
    assert result["images"] == 1


def test_split_does_not_overwrite_duplicate_basenames(tmp_path: Path) -> None:
    import csv
    import hashlib

    import cv2
    import numpy as np

    manifest = tmp_path / "manifest.csv"
    rows = []
    for index in range(2):
        folder = tmp_path / f"source{index}"
        folder.mkdir()
        image = folder / "same.jpg"
        cv2.imwrite(str(image), np.full((16, 16, 3), index * 80, dtype=np.uint8))
        label = folder / "same.txt"
        label.write_text("0 0.5 0.5 0.5 0.5\n", encoding="utf-8")
        rows.append({"path": str(image), "split": "train_pool", "sha256": hashlib.sha256(image.read_bytes()).hexdigest(), "label_path": str(label)})
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader(); writer.writerows(rows)
    output = tmp_path / "out"
    split_dataset(manifest, output, ratio=1.0)
    assert len(list((output / "images/train").glob("*.jpg"))) == 2


def test_split_excludes_training_images_that_duplicate_any_gold(tmp_path: Path) -> None:
    gold = tmp_path / "gold.jpg"
    duplicate = tmp_path / "same_pixels_different_name.jpg"
    unique = tmp_path / "unique.jpg"
    label = tmp_path / "label.txt"
    gold.write_bytes(b"same image contents")
    duplicate.write_bytes(gold.read_bytes())
    unique.write_bytes(b"different image contents")
    label.write_text("0 0.5 0.5 0.5 0.5\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "path,split,sha256,label_path\n"
        f"{gold},gold,1234,\n{duplicate},train_pool,1234,{label}\n"
        f"{unique},train_pool,5678,{label}\n",
        encoding="utf-8",
    )
    validation = validate_manifest(manifest, {}, tmp_path / "validation.md")
    assert not validation["gates"]["gold_overlap"]
    assert validation["gold_overlap"] == 1
    output = tmp_path / "ppe"
    assert split_dataset(manifest, output) == {"train": 1, "val": 0, "test": 0}
    training_images = list((output / "images/train").glob("*.jpg"))
    assert [image.read_bytes() for image in training_images] == [unique.read_bytes()]
    assert gold.read_bytes() == duplicate.read_bytes()


def test_split_refuses_to_reuse_output_containing_new_gold(tmp_path: Path) -> None:
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"previous training image now reserved as gold")
    label = tmp_path / "frame.txt"
    label.write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    row = f"{image},{{split}},1234,{label}\n"
    header = "path,split,sha256,label_path\n"
    manifest.write_text(header + row.format(split="train_pool"), encoding="utf-8")
    output = tmp_path / "ppe"
    assert split_dataset(manifest, output)["train"] == 1

    manifest.write_text(header + row.format(split="gold"), encoding="utf-8")
    with pytest.raises(ValueError, match="gold"):
        split_dataset(manifest, output)
    assert not (output / "images/test").exists()


def test_kaggle_package_preserves_unrelated_files_and_copies_notebook(tmp_path: Path) -> None:
    project = Path(__file__).resolve().parents[1]
    notebook = project / "notebooks/kaggle_train_sh17.ipynb"
    output = tmp_path / "package"
    output.mkdir()
    stale = output / "stale.txt"
    stale.write_text("prior package", encoding="utf-8")

    assert create_kaggle_package(project, tmp_path / "ppe", output) == output
    assert stale.read_text(encoding="utf-8") == "prior package"
    assert (output / notebook.name).read_bytes() == notebook.read_bytes()


def test_split_rejects_exact_duplicate_across_train_and_validation(tmp_path: Path) -> None:
    manifest = tmp_path / "manifest.csv"
    label = tmp_path / "box.txt"
    label.write_text("0 0.5 0.5 0.5 0.5", encoding="utf-8")
    images = [tmp_path / "scene-a__0.jpg", tmp_path / "scene-b__0.jpg"]
    for image in images:
        image.write_bytes(b"same")
    manifest.write_text("path,split,sha256,label_path\n" + "".join(
        f"{image},train_pool,identical,{label}\n" for image in images
    ), encoding="utf-8")
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="same image in train and val"):
        split_dataset(manifest, output, ratio=.5)
    assert not output.exists()

    # A rerun with a different assignment must also check the existing output.
    split_dataset(manifest, output, ratio=1)
    manifest.write_text("path,split,sha256,label_path\n" + "".join(
        f"{image},train_pool,{digest},{label}\n"
        for image, digest in zip(images, ("identical", "other"), strict=True)
    ), encoding="utf-8")
    with pytest.raises(ValueError, match="same image in train and val"):
        split_dataset(manifest, output, ratio=.5)


@pytest.mark.parametrize("box", ["0.5 0.5 0 0.4", "0.1 0.5 0.4 0.4", "0.5 0.5 0.001 0.001"])
def test_validation_rejects_invalid_box_geometry(tmp_path: Path, box: str) -> None:
    import cv2
    import numpy as np

    image = tmp_path / "image.jpg"
    assert cv2.imwrite(str(image), np.zeros((32, 64, 3), dtype=np.uint8))
    label = image.with_suffix(".txt")
    label.write_text(f"0 {box}\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(f"path,split,sha256,label_path\n{image},train_pool,digest,{label}\n", encoding="utf-8")
    result = validate_manifest(manifest, {"validation": {"min_box_area": .0001}}, tmp_path / "report.md")
    assert result["corrupt"] == 1 and not result["gates"]["corrupt_ratio"]
