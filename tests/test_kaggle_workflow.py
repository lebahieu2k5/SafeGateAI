from __future__ import annotations

import argparse
import ast
import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
import yaml

from safegate.pipeline.cloud_artifacts import (
    extract_archive,
    redact,
    safe_member,
    verify_results,
    write_checksums,
)
from safegate.pipeline.sh17 import (
    find_dataset,
    listed_images,
    ppe_training_sample,
    prepare_four_class_ppe,
    prepare_legacy_ppe,
    prepare_sh17,
)
from scripts import auto_pipeline, import_results, kaggle_train

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "configs/class_map.yaml"
NAMES = ["person", "head", "hardhat", "safety-vest", "gloves"]


def test_ppe_training_sample_includes_rare_classes_and_background() -> None:
    paths = [Path(f"{i}.jpg") for i in range(8)]
    box = (.5, .5, .2, .2)
    records = {path: [] for path in paths}
    records[paths[5]] = [("safety-vest", box)]
    records[paths[6]] = [("hardhat", box)]
    records[paths[7]] = [("hardhat", box), ("safety-vest", box)]
    assert ppe_training_sample(records, 4) == [paths[5], paths[6], paths[7], paths[0]]


@pytest.mark.parametrize("keep_ids", [False, True])
def test_legacy_ppe_maps_explicit_labels_and_preserves_splits(tmp_path: Path, keep_ids: bool) -> None:
    root = tmp_path / "original"
    for split in ("train", "valid"):
        (root / split / "images").mkdir(parents=True)
        (root / split / "labels").mkdir()
        (root / split / "images/example.jpg").write_bytes(split.encode())
        (root / split / "labels/example.txt").write_text(
            "3 .5 .5 .2 .2\n8 .5 .5 .2 .2\n9 .5 .5 .2 .2\n", encoding="utf-8",
        )
    (root / "data.yaml").write_text(yaml.safe_dump({"names": [*map(str, range(8)), "helmet", "safety_vest"]}))
    stage = tmp_path / "stage"
    _, names = prepare_legacy_ppe(root, stage, tmp_path, seed=42, limit=4,
                                  keep_ids=keep_ids, repeat_vests=int(keep_ids))
    expected_ids = (8, 9) if keep_ids else (0, 1)
    assert names == ([*map(str, range(8)), "helmet", "safety_vest"] if keep_ids else ["hardhat", "safety-vest"])
    labels = [f"{class_id} 0.5 0.5 0.2 0.2" for class_id in expected_ids]
    assert (stage / "labels/train/example.txt").read_text().splitlines() == labels
    if keep_ids:
        assert (stage / "labels/train/vest_repeat_example.txt").read_text().splitlines() == labels
        assert (stage / "images/train/vest_repeat_example.jpg").read_bytes() == b"train"
    assert len(list((stage / "images/val").iterdir())) == 1
    assert (stage / "images/val/example.jpg").read_bytes() == b"valid"


def test_seed_trainer_keeps_the_loaded_head_and_its_inference_mode(monkeypatch) -> None:
    class DetectionModel:
        def __init__(self) -> None:
            self.yaml = {"end2end": True}
            self.end2end = False
            self.head = [1, 2, 3]

        def float(self):
            return self

        def state_dict(self):
            return {"head": self.head}

    monkeypatch.setitem(sys.modules, "ultralytics.models.yolo.detect", SimpleNamespace(DetectionTrainer=object))
    monkeypatch.setitem(sys.modules, "ultralytics.nn.tasks", SimpleNamespace(DetectionModel=DetectionModel))
    namespace = runpy.run_path(str(REPO / "kaggle/kernel/train_sh17.py"))
    source = DetectionModel()
    output = namespace["seed_trainer"]()().get_model(cfg=source.yaml, weights=source)
    assert output.state_dict() == source.state_dict()
    assert output.head is not source.head
    assert output.yaml["end2end"] is False
    assert source.yaml["end2end"] is True


def test_four_class_ppe_stages_only_train_and_validation(tmp_path: Path) -> None:
    root = tmp_path / "dataset"
    names = ["helmet", "no_helmet", "vest", "no_vest"]
    labels = "".join(f"{i} .5 .5 .2 .2\n" for i in range(4))
    for split in ("train", "val", "test"):
        (root / "images" / split).mkdir(parents=True)
        (root / "labels" / split).mkdir(parents=True)
        (root / "images" / split / "sample.jpg").write_bytes(split.encode())
        (root / "labels" / split / "sample.txt").write_text(labels, encoding="utf-8")
    (root / "data.yaml").write_text(yaml.safe_dump({"names": names}), encoding="utf-8")

    data, actual_names = prepare_four_class_ppe(root, tmp_path / "stage", tmp_path, seed=42, limit=1)

    assert actual_names == names
    assert (data.parent / "labels/train/sample.txt").read_text(encoding="utf-8") == labels
    assert not (data.parent / "images/test").exists()


@pytest.mark.parametrize(
    ("validation_list", "message"),
    [("# empty split\n", "rỗng"), ("train.jpg\n", "nhiều lần"), ("missing.jpg\n", "Thiếu tệp")],
)
def test_sh17_rejects_invalid_validation_lists(tmp_path: Path, validation_list: str, message: str) -> None:
    images = tmp_path / "images"
    images.mkdir()
    (images / "train.jpg").touch()
    (tmp_path / "train_files.txt").write_text("# generated fixture\ntrain.jpg\n", encoding="utf-8")
    (tmp_path / "val_files.txt").write_text(validation_list, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        listed_images(tmp_path)


def test_kaggle_bundle_uses_only_explicit_sources(tmp_path: Path) -> None:
    settings = kaggle_train.config(REPO / "configs/kaggle.yaml", dry_run=True)
    plan = kaggle_train.make_plan(settings, ["E1"], True, None)
    kaggle_train.bundle(plan, tmp_path)
    assert {file.name for file in tmp_path.iterdir()} == {"kernel.py", "kernel-metadata.json"}
    metadata = json.loads((tmp_path / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert metadata["is_private"] and metadata["enable_gpu"] and metadata["enable_internet"]
    assert metadata["dataset_sources"] == [kaggle_train.SH17]
    assert metadata["kernel_sources"] == metadata["competition_sources"] == []
    source = ast.parse((tmp_path / metadata["code_file"]).read_text(encoding="utf-8"))
    first = source.body[0]
    assert isinstance(first, ast.Assign)
    files = json.loads(ast.literal_eval(first.value))
    assert set(files) == set(kaggle_train.UPLOAD_FILES.values()) | {"plan.json"}
    assert all("inbox" not in name and "gold" not in name and ".env" not in name for name in files)


def test_yolo26n_kaggle_plan_is_private_and_time_bounded(tmp_path: Path) -> None:
    settings = kaggle_train.config(REPO / "configs/kaggle.yaml", dry_run=True)
    plan = kaggle_train.make_plan(settings, ["E3"], True, None)
    kaggle_train.bundle(plan, tmp_path)
    metadata = json.loads((tmp_path / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert metadata["is_private"] and metadata["dataset_sources"] == [kaggle_train.SH17]
    assert 0 < plan["finalize_seconds"] < plan["session_seconds"] <= 1800
    assert kaggle_train.KAGGLE_MODELS["E3"] == "yolo26n"
    assert kaggle_train.re.fullmatch(kaggle_train.OUTPUT_FILTER, "safegate-results/E3/best.onnx")
    trial = kaggle_train.make_plan(settings, ["E3"], False, None)
    assert trial["sample_limit"] == settings["yolo26_trial"]["images_per_split"]
    assert trial["imgsz"] == settings["yolo26_trial"]["imgsz"]


def test_kaggle_file_listing_can_return_only_artifact_basenames(monkeypatch) -> None:
    listing = json.dumps([{"name": "best.onnx", "size": 1024}, {"name": "manifest_results.json", "size": 512}])
    monkeypatch.setattr(kaggle_train, "call_cli", lambda *args: (0, listing))
    kaggle_train.check_download_size("owner/kernel")


def test_kaggle_hidden_kernel_is_missing_only_before_first_push(monkeypatch) -> None:
    reply = "Cannot access kernel 'owner/new-slug' (Permission 'kernels.get' was denied)."
    monkeypatch.setattr(kaggle_train, "call_cli", lambda *args: (1, reply))
    monkeypatch.setattr(kaggle_train, "save_state", lambda state: None)
    job = {"kernel": "owner/new-slug", "status": "prepared"}
    assert kaggle_train.status(job, {}) == "missing"
    job["push_attempts"] = 1
    with pytest.raises(RuntimeError, match="kernels.get"):
        kaggle_train.status(job, {})


def test_resume_metadata_must_stay_in_same_account() -> None:
    settings = kaggle_train.config(REPO / "configs/kaggle.yaml", dry_run=True)
    parent = kaggle_train.make_plan(settings, ["E1"], False, None)
    plan = kaggle_train.make_plan(settings, ["E1"], False, parent)
    assert kaggle_train.kernel_metadata(plan)["kernel_sources"] == [parent["kernel"]]
    plan["parent_kernel"] = "another-account/example"
    with pytest.raises(ValueError, match="cùng tài khoản"):
        kaggle_train.kernel_metadata(plan)


def test_sh17_uses_actual_yaml_order_preserves_splits_and_drops_shoes(
    tmp_path: Path,
) -> None:
    root = tmp_path / "mount" / "sh17-dataset-for-ppe-detection" / "data"
    (root / "images").mkdir(parents=True)
    (root / "labels").mkdir()
    order = ["helmet", "person", "head", "shoes", "safety-vest", "gloves", "hands"]
    (root / "sh17.yaml").write_text(yaml.safe_dump({"names": order}), encoding="utf-8")
    for split in ("train", "val"):
        filename = f"{split}.jpg"
        (root / f"{split}_files.txt").write_text(filename, encoding="utf-8")
        (root / "images" / filename).write_bytes(split.encode())
        (root / "labels" / f"{split}.txt").write_text(
            "0 .5 .4 .2 .2\n1 .5 .5 .7 .8\n2 .5 .4 .3 .3\n3 .5 .5 .5 .5\n",
            encoding="utf-8",
        )
    dataset = find_dataset(tmp_path / "mount", "sh17-dataset-for-ppe-detection")
    assert dataset == root
    stage = tmp_path / "staged"
    stats = tmp_path / "stats"
    data, names = prepare_sh17(root, stage, stats, CONFIG, seed=42, synthetic=True)
    assert names == NAMES
    assert yaml.safe_load(data.read_text())["val"] == "images/val"
    assert not (stage / "images/test").exists()
    label = stage / "labels/train/train.txt"
    assert [line.split()[0] for line in label.read_text().splitlines()] == ["2", "0", "1"]
    staged_image = stage / "images/train/train.jpg"
    assert staged_image.samefile(root / "images/train.jpg")
    assert "helmet_area_in_best_head" in (stats / "helmet_head_stats.csv").read_text()
    (root / "images" / "val.jpg").write_bytes(b"train")
    with pytest.raises(ValueError, match="trùng nội dung"):
        prepare_sh17(root, tmp_path / "leaked", stats, CONFIG, seed=42)


@pytest.mark.parametrize(("status", "output", "expected"), [
    (0, 'owner/job has status "KernelWorkerStatus.RUNNING"', "running"),
    (0, 'owner/job has status "COMPLETE"', "complete"),
    (0, 'owner/job has status "CANCELLED"', "cancel"),
    (0, 'owner/job has status "KernelWorkerStatus.CANCEL_ACKNOWLEDGED"', "cancel"),
    (0, 'owner/job has status "ERROR"\nFailure message "GPU quota exhausted"', "quota"),
    (1, "404 Client Error", "missing"),
])
def test_cli_statuses(status: int, output: str, expected: str) -> None:
    assert kaggle_train.parse_status(status, output) == expected


def test_closes_poll_after_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    def observe(job, state):
        calls.append("status")
        return "running"
    monkeypatch.setattr(kaggle_train, "status", observe)
    monkeypatch.setattr(kaggle_train, "save_state", lambda state: None)
    assert kaggle_train.wait({}, {}, 1) == "poll_timeout"
    assert calls == []


def fake_output(path: Path, plan: dict) -> None:
    folder = path / "E1"
    folder.mkdir(parents=True)
    for name in ("best.pt", "last.pt", "best.onnx", "results.csv"):
        (folder / name).write_bytes(name.encode())
    (folder / "args.yaml").write_text("imgsz: 320\nbatch: 1\n", encoding="utf-8")
    (folder / "metrics.json").write_text('{"map50":0.5, "map50_95":0.2}', encoding="utf-8")
    manifest = {
        **plan, "schema": 1, "classes": NAMES,
        "results": {"E1": {"model": "yolo11n", "elapsed_seconds": 1, "completed": True}},
        "runtime": {"torch": "mock", "ultralytics": "mock", "cuda": "mock", "device": "mock"},
    }
    (folder / ".done").write_text("complete", encoding="utf-8")
    (path / "manifest_results.json").write_text(json.dumps(manifest), encoding="utf-8")
    write_checksums(path)


def test_submit_poll_fetch_import_and_repeat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    local = tmp_path / "local"
    (local / "data/inbox/gold").mkdir(parents=True)
    (local / "configs").mkdir()
    (local / "configs/class_map.yaml").write_bytes(CONFIG.read_bytes())
    (local / "configs/pipeline.yaml").write_bytes((REPO / "configs/pipeline.yaml").read_bytes())
    settings = kaggle_train.config(REPO / "configs/kaggle.yaml", dry_run=True)
    plan = kaggle_train.make_plan(settings, ["E1"], False, None)
    monkeypatch.setattr(kaggle_train, "ROOT", local)
    monkeypatch.setattr(import_results, "ROOT", local)
    monkeypatch.setattr(kaggle_train, "make_plan", lambda *args: plan)
    monkeypatch.setattr(kaggle_train, "bundle", lambda *_: None)
    monkeypatch.setattr(kaggle_train.time, "sleep", lambda _: None)
    statuses = iter(("missing", "running", "complete", "complete", "complete", "complete"))
    calls = []

    def call(*args, **kwargs):
        calls.append(args[1])
        if args[1] == "status":
            state = next(statuses)
            return (1, "404") if state == "missing" else (0, f'job has status "{state}"')
        if args[1] == "push":
            return 0, "Kernel version 1 successfully pushed"
        if args[1] == "files":
            return 0, '[{"name":"safegate-results/checksums.sha256","size":100}]'
        if args[1] == "output":
            path = Path(args[args.index("-p") + 1]) / "safegate-results"
            fake_output(path, plan)
            return 0, ""
        raise AssertionError(args)

    def run_import(command, **kwargs):
        code = import_results.do_import(Path(command[2]), command[4])
        return argparse.Namespace(returncode=code)

    monkeypatch.setattr(kaggle_train, "call_cli", call)
    monkeypatch.setattr(kaggle_train.subprocess, "run", run_import)
    args = argparse.Namespace(status=False, fetch=False, smoke=False, resume_chain=False, retry=False)
    assert kaggle_train.run_campaign(args, "job", settings, ["E1"]) == 0
    assert kaggle_train.run_campaign(args, "job", settings, ["E1"]) == 0
    args.resume_chain = True
    assert kaggle_train.run_campaign(args, "job", settings, ["E1"]) == 0
    assert calls.count("push") == calls.count("output") == 1
    csv = (local / "data/cloud_results/experiments.csv").read_text(encoding="utf-8")
    assert len(csv.splitlines()) == 2
    assert "val SH17 (không phải gold)" in csv
    artifacts = local / "data/cloud_results" / plan["run_id"]
    assert "Chưa đánh giá trên gold" in (artifacts / "RUN_REPORT.md").read_text(encoding="utf-8")
    assert not (local / "models").exists()
    (artifacts / "safegate-results/E1/best.pt").write_bytes(b"damaged")
    with pytest.raises(ValueError, match="SHA-256"):
        verify_results(artifacts / "safegate-results")


def test_archive_budget_and_log_redaction(tmp_path: Path) -> None:
    archive = tmp_path / "results.zip"
    with ZipFile(archive, "w") as output:
        output.writestr("safegate-results/manifest_results.json", "{}")
    with pytest.raises(ValueError, match="vượt giới hạn"):
        extract_archive(archive, tmp_path, max_bytes=1)
    unpacked = tmp_path / "unpacked"
    unpacked.mkdir()
    extract_archive(archive, unpacked, max_bytes=10)
    assert (unpacked / "safegate-results/manifest_results.json").read_text() == "{}"
    raw = "KAGGLE_API_TOKEN=placeholder-demo and https://example.test/?credential=marker"
    cleaned = redact(raw)
    assert "placeholder-demo" not in cleaned and "marker" not in cleaned
    assert "[REDACTED]" in cleaned
    with pytest.raises(ValueError, match="không hợp lệ"):
        safe_member(tmp_path, "../report.txt")


def test_done_experiment_is_copied_without_training(tmp_path: Path) -> None:
    train = runpy.run_path(str(REPO / "kaggle/kernel/train_sh17.py"))["train_experiment"]
    parent = tmp_path / "previous"
    output = tmp_path / "current"
    prior = parent / "E1"
    prior.mkdir(parents=True)
    output.mkdir()
    (prior / ".done").write_text("completed", encoding="utf-8")
    (prior / "summary.json").write_text('{"completed":true}', encoding="utf-8")
    plan = {"smoke": False, "epochs": 3, "synthetic": True, "imgsz": 320}
    assert train("E1", plan, tmp_path, output, tmp_path / "unused", NAMES, 10, parent) == {
        "completed": True,
    }
    assert (output / "E1/.done").is_file()


def test_gold_threshold_is_inclusive() -> None:
    assert not import_results.passes_gold(.6999, .70)
    assert import_results.passes_gold(.70, .70)
    assert not import_results.passes_gold(float("nan"), .70)


def test_cli_checks_download_size_before_fetching(monkeypatch: pytest.MonkeyPatch) -> None:
    response = [{"name": "safegate-results/E1/best.pt", "size": kaggle_train.MAX_BYTES + 1}]
    monkeypatch.setattr(kaggle_train, "call_cli", lambda *args: (0, json.dumps(response)))
    with pytest.raises(ValueError, match="vượt giới hạn tải"):
        kaggle_train.check_download_size("owner/kernel/1")


def test_inbox_pipeline_preserves_the_cloud_ledger(tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    inbox = tmp_path / "data/inbox"
    inbox.mkdir(parents=True)
    path = inbox.parent / "pipeline_state.json"
    ledger = {"mock": [{"run_id": "0123456789ab"}]}
    path.write_text(json.dumps({"kaggle": ledger}), encoding="utf-8")
    monkeypatch.setattr(auto_pipeline, "ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["auto_pipeline", "--mode", "local", "--force",
                                      "--inbox", "data/inbox"])
    assert auto_pipeline.main() == 0
    assert json.loads(path.read_text(encoding="utf-8"))["kaggle"] == ledger


def test_gold_is_staged_without_linking_to_the_inbox(tmp_path: Path) -> None:
    gold = tmp_path / "gold"
    (gold / "images").mkdir(parents=True)
    (gold / "labels").mkdir()
    image = gold / "images/frame.jpg"
    label = gold / "labels/frame.txt"
    image.write_bytes(b"fixture")
    label.write_text("0 .5 .5 .2 .2\n", encoding="utf-8")
    yaml_path, items = import_results.stage_gold(gold, tmp_path / "stage", NAMES)
    assert not items[0].samefile(image)
    assert yaml.safe_load(yaml_path.read_text(encoding="utf-8"))["test"] == "images"
    items[0].write_bytes(b"edited staging fixture")
    assert image.read_bytes() == b"fixture"
