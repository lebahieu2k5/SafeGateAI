from pathlib import Path
from tempfile import TemporaryDirectory

from hypothesis import given, settings
from hypothesis import strategies as st
from pytest import approx

from safegate.core.geometry import Box, Point, crossed_line, direction
from safegate.pipeline.split import split_dataset
from safegate.vision.media_web import normalize


@given(st.integers(0, 639), st.integers(0, 359),
       st.integers(1, 640), st.integers(1, 360))
def test_normalized_box_round_trip_on_rectangular_frame(x: int, y: int, w: int, h: int) -> None:
    width, height = 640, 360
    box = Box(x, y, min(x + w, width), min(y + h, height))
    scaled = normalize(box, width, height)
    assert (scaled.x1 * width, scaled.y1 * height, scaled.x2 * width, scaled.y2 * height) == approx(
        (box.x1, box.y1, box.x2, box.y2)
    )


@given(st.integers(-1000, 1000), st.integers(-1000, 1000),
       st.integers(1, 1000), st.integers(1, 1000), st.integers(-1000, 1000))
def test_intersection_fraction_is_bounded(x: int, y: int, width: int, height: int, offset: int) -> None:
    first = Box(x, y, x + width, y + height)
    second = Box(x + offset, y, x + offset + width, y + height)
    assert first.intersection_over_area(first) == 1
    assert 0 <= first.intersection_over_area(second) <= 1
    assert first.intersection_over_area(second) == second.intersection_over_area(first)


@given(st.integers(0, 100), st.integers(1, 100), st.integers(1, 100))
def test_line_and_trajectory_reversal_flip_crossing_direction(x: int, above: int, below: int) -> None:
    start, end = Point(0, 0), Point(100, 0)
    before, after = Point(x, -above), Point(x, below)
    assert crossed_line(before, after, start, end)
    assert crossed_line(after, before, start, end)
    assert direction(before, after, start, end) == "entering"
    assert direction(after, before, start, end) == "exiting"
    assert direction(before, after, end, start) == "exiting"


@given(st.integers(0, 9999), st.integers(2, 8))
@settings(max_examples=12, deadline=None)
def test_group_split_keeps_all_frames_and_fills_both_splits(seed: int, large_group: int) -> None:
    root = Path("dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_test_fixtures")
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as directory:
        workspace = Path(directory)
        label = workspace / "box.txt"
        label.write_text("0 0.5 0.5 0.5 0.5\n", encoding="utf-8")
        rows = []
        for group, group_size in (("a", large_group), ("b", 1), ("c", 1), ("d", 1)):
            for frame in range(group_size):
                image = workspace / f"{group}__{frame}.jpg"
                unique_contents = f"{group}{frame}"
                image.write_text(unique_contents, encoding="utf-8")
                rows.append(f"{image},train_pool,{unique_contents},{label}\n")
        manifest = workspace / "manifest.csv"
        manifest.write_text("path,split,sha256,label_path\n" + "".join(rows), encoding="utf-8")
        output = workspace / "out"
        counts = split_dataset(manifest, output, ratio=0.5, seed=seed)
        groups = {}
        for split in ("train", "val"):
            images = list((output / "images" / split).glob("*.jpg"))
            assert len(images) == counts[split]
            groups[split] = {image.stem.split("__", 1)[0] for image in images}
        assert len(groups["train"]) == len(groups["val"]) == 2
        assert groups["train"].isdisjoint(groups["val"])
        assert groups["train"] | groups["val"] == {"a", "b", "c", "d"}
        assert sum(counts.values()) == len(rows)
