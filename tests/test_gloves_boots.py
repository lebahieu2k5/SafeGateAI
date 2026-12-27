from pathlib import Path

import pytest

from scripts.prepare_gloves_boots import detection_row, payload_files, prepare


def test_polygon_is_converted_to_detection_without_changing_class():
    row, converted = detection_row("1 0.1 0.2 0.5 0.2 0.5 0.8 0.1 0.8")
    assert converted
    assert row == "1 0.3 0.5 0.4 0.6"


def test_box_is_preserved():
    assert detection_row("0 0.5 0.5 0.2 0.4") == ("0 0.5 0.5 0.2 0.4", False)


@pytest.mark.parametrize("line", ["2 0.5 0.5 0.1 0.1", "0 nan 0.5 0.1 0.1",
                                  "1 0.5 0.5 0 0.1", "1 0.1 0.1 0.9 0.9",
                                  "1 0 0 1 1 0", "1 0 0 0 0 0 0"])
def test_invalid_annotation_is_rejected(line):
    with pytest.raises(ValueError):
        detection_row(line)


def test_staging_cannot_overwrite_source(tmp_path: Path):
    with pytest.raises(ValueError, match="separate"):
        prepare(tmp_path, tmp_path / "seed.pt", tmp_path, "example")


def test_checksums_exclude_upload_metadata_consumed_by_kaggle(tmp_path: Path):
    for name in ("dataset-metadata.json", "checksums.sha256", "seed.pt", "source_manifest.json"):
        (tmp_path / name).write_text("fixture", encoding="utf-8")
    assert {p.name for p in payload_files(tmp_path)} == {"seed.pt", "source_manifest.json"}