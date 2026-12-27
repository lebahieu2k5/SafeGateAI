from pathlib import Path

from scripts.evaluate_events import main as evaluate_events_main
from scripts.prepare_dataset import canonical, prepare


def test_class_aliases() -> None:
    assert canonical("helmet") == "hardhat"
    assert canonical("safety_vest") == "safety-vest"
    assert canonical("unknown-object") is None


def test_prepare_keeps_group_together(tmp_path: Path) -> None:
    source = tmp_path / "source"
    names = source / "names.txt"
    names.parent.mkdir(parents=True)
    names.write_text("person\nhelmet\nvest\nextra\n", encoding="utf-8")
    images = source / "images"
    labels = source / "labels"
    images.mkdir()
    labels.mkdir()
    for index in range(2):
        (images / f"videoA__{index}.jpg").write_bytes(b"image")
        (labels / f"videoA__{index}.txt").write_text("0 0.5 0.5 0.5 0.5\n1 0.5 0.2 0.2 0.2\n3 0.1 0.1 0.1 0.1\n", encoding="utf-8")
    counts = prepare(source, tmp_path / "out", names, seed=1)
    assert sum(counts.values()) == 2
    assigned = [p.parent.name for p in (tmp_path / "out/images").rglob("*.jpg")]
    assert len(set(assigned)) == 1
    label = next((tmp_path / "out/labels").rglob("*.txt"))
    assert label.read_text(encoding="utf-8").splitlines() == [
        "0 0.5 0.5 0.5 0.5", "1 0.5 0.2 0.2 0.2"
    ]


def test_event_metrics_writes_only_metric_columns(tmp_path: Path, monkeypatch) -> None:
    truth = tmp_path / "truth.csv"
    pred = tmp_path / "pred.csv"
    output = tmp_path / "metrics.csv"
    truth.write_text("event_id,violation\n1,True\n2,False\n", encoding="utf-8")
    pred.write_text("event_id,violation\n1,True\n2,True\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["evaluate_events", "--ground-truth", str(truth),
                                      "--predictions", str(pred), "--output", str(output)])
    assert evaluate_events_main() == 0
    assert output.read_text(encoding="utf-8").splitlines()[1].startswith("1,1,0,")
    assert output.read_text(encoding="utf-8").splitlines()[0].endswith(",tn,false_alarm_rate")
    assert output.read_text(encoding="utf-8").splitlines()[1].endswith(",0,1.0")
