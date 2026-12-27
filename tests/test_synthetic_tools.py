import sys
from pathlib import Path

import pytest

from scripts import make_synthetic_dataset


def test_synthetic_generator_preserves_existing_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = tmp_path / "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO"
    output.mkdir()
    existing = output / "sentinel.txt"
    existing.write_text("preserve", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["make_synthetic_dataset.py", "--output", str(output), "--images", "1"])

    with pytest.raises(SystemExit, match="2"):
        make_synthetic_dataset.main()
    assert existing.read_text(encoding="utf-8") == "preserve"
