"""Package, submit, resume, and retrieve private SafeGate Kaggle experiments."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess  # nosec B404
import sys
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml
from filelock import FileLock

from safegate.pipeline.cloud_artifacts import (
    FOUR_CLASS_PPE_DATASET,
    KAGGLE_MODELS,
    LEGACY_PPE_DATASET,
    MAX_BYTES,
    ORIGINAL_PPE_DATASET,
    atomic_json,
    digest,
    redact,
    update_state,
    verify_results,
)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SH17 = "mugheesahmad/sh17-dataset-for-ppe-detection"
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,55}\Z")
ACTIVE = {"queued", "pending", "running", "submitted", "new_script", "cancel_requested"}
TERMINAL = {"complete", "error", "cancel", "quota"}
OUTPUT_FILTER = (
    r"^safegate-results/(?:checksums\.sha256|manifest_results\.json|training\.log|"
    r"dataset_stats\.csv|helmet_head_stats\.csv|E[123]/(?:\.done|best\.(?:pt|onnx)|last\.pt|"
    r"results\.csv|args\.yaml|(?:metrics|summary)\.json|Box(?:PR|F1|P|R)_curve\.png|"
    r"confusion_matrix(?:_normalized)?\.png))$"
)
UPLOAD_FILES = {
    "kaggle/kernel/train_sh17.py": "train_sh17.py",
    "kaggle/kernel/requirements.txt": "requirements.txt",
    "src/safegate/pipeline/cloud_artifacts.py": "safegate/pipeline/cloud_artifacts.py",
    "src/safegate/pipeline/sh17.py": "safegate/pipeline/sh17.py",
    "scripts/__init__.py": "scripts/__init__.py",
    "scripts/map_classes.py": "scripts/map_classes.py",
    "configs/class_map.yaml": "class_map.yaml",
    "configs/pipeline.yaml": "pipeline.yaml",
}
BOOTSTRAP = """
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="safegate-code-") as directory:
    root = Path(directory)
    for name, content in json.loads(_SAFEGATE_BUNDLE).items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(root)}
    child = subprocess.run([sys.executable, "-u", str(root / "train_sh17.py"),
                            "--bundle", str(root)], cwd=root, env=env,
                           timeout=_SAFEGATE_TIMEOUT,
                           check=False)
    raise SystemExit(child.returncode)
"""


def config(path: Path, *, dry_run: bool) -> dict[str, Any]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise TypeError("Cấu hình Kaggle phải là mapping")
    owner = raw.get("owner") or ("your-kaggle-user" if dry_run else "")
    if not isinstance(owner, str) or not SLUG.fullmatch(owner):
        raise ValueError("Điền username Kaggle trong configs/kaggle.yaml")
    for key in ("slug", "accelerator"):
        value = raw.get(key)
        rule = SLUG if key == "slug" else re.compile(r"Nvidia[A-Za-z0-9]{2,32}\Z")
        if not isinstance(value, str) or not rule.fullmatch(value):
            raise ValueError(f"Cấu hình {key} không hợp lệ")
    for key in ("epochs", "patience", "batch", "workers", "imgsz", "session_seconds",
                "finalize_seconds", "poll_seconds", "max_chain_runs"):
        if type(raw.get(key)) is not int or raw[key] < (0 if key == "workers" else 1):
            raise ValueError(f"Cấu hình {key} phải là số nguyên hợp lệ")
    if raw["finalize_seconds"] >= raw["session_seconds"] or raw["poll_seconds"] > 600:
        raise ValueError("Ngân sách phiên/thăm dò không hợp lệ")
    if raw.get("dataset") != SH17 or raw.get("internet") is not True:
        raise ValueError("Workflow sử dụng SH17 chính thức và yêu cầu internet để cài wheel")
    if type(raw.get("enable_hands")) is not bool:
        raise ValueError("enable_hands phải là true hoặc false")
    return {**raw, "owner": owner}


def kernel_metadata(plan: dict[str, Any]) -> dict[str, Any]:
    owner, slug = plan["kernel"].split("/")
    if not all(SLUG.fullmatch(value) for value in (owner, slug)):
        raise ValueError("Kernel id/slug không hợp lệ")
    if plan["dataset"] != SH17 or plan["synthetic"]:
        raise ValueError("Chỉ đóng gói kernel Kaggle cho SH17 đã cấu hình")
    sources = list(dict.fromkeys(plan[key] for key in ("parent_kernel", "initial_kernel") if plan.get(key)))
    datasets = [SH17]
    if plan.get("legacy_ppe"):
        expected = ORIGINAL_PPE_DATASET if plan.get("seed_weights") else LEGACY_PPE_DATASET
        if plan.get("four_class"):
            expected = FOUR_CLASS_PPE_DATASET
        if plan["legacy_ppe"] != expected or owner != expected.split("/")[0]:
            raise ValueError("Nguồn PPE cũ phải thuộc đúng tài khoản")
        datasets.append(expected)
    if seed := plan.get("seed_weights"):
        if (not re.fullmatch(r"[a-f0-9]{64}", seed["sha256"])
                or seed["dataset"] != f"{owner}/safegate-ppe-seed-{seed['sha256'][:12]}"):
            raise ValueError("Dataset trọng số khởi tạo phải thuộc cùng tài khoản")
        datasets.append(seed["dataset"])
    if any(not re.fullmatch(re.escape(owner) + r"/[a-z0-9-]{1,56}", source)
           for source in sources):
        raise ValueError("Kernel cha phải thuộc cùng tài khoản")
    return {"id": plan["kernel"], "title": slug.replace("-", " "), "code_file": "kernel.py",
            "language": "python", "kernel_type": "script", "is_private": True,
            "enable_gpu": True, "enable_internet": True, "dataset_sources": datasets,
            "kernel_sources": sources, "competition_sources": []}


def bundle(plan: dict[str, Any], target: Path) -> None:
    metadata = kernel_metadata(plan)
    contents = {dest: (ROOT / source).read_text(encoding="utf-8")
                for source, dest in UPLOAD_FILES.items()}
    for name, content in contents.items():
        if redact(content) != content:
            raise ValueError(f"Gói Kaggle có chuỗi giống bí mật trong {name}")
    contents["plan.json"] = json.dumps(plan, ensure_ascii=False)
    script = (f"_SAFEGATE_BUNDLE = {json.dumps(contents, ensure_ascii=True)!r}\n"
              f"_SAFEGATE_TIMEOUT = {plan['session_seconds']}\n" + BOOTSTRAP)
    compile(script, "kernel.py", "exec")
    target.mkdir(parents=True, exist_ok=True)
    (target / "kernel.py").write_text(script, encoding="utf-8")
    atomic_json(target / "kernel-metadata.json", metadata)


def cli_path() -> Path:
    exe = Path(sys.executable).with_name("kaggle.exe" if os.name == "nt" else "kaggle")
    if not exe.is_file():
        raise ValueError("Cài CLI bằng pip install -r requirements-kaggle.txt")
    return exe


def has_auth() -> bool:
    if "KAGGLE_API_TOKEN" in os.environ or {"KAGGLE_USERNAME", "KAGGLE_KEY"} <= os.environ.keys():
        return True
    default = Path.home() / ".kaggle"
    custom = Path(os.environ.get("KAGGLE_CONFIG_DIR", str(default)))
    return any((folder / name).is_file() for folder in {default, custom}
               for name in ("credentials.json", "access_token", "access_token.txt", "kaggle.json"))


def call_cli(*args: str, timeout: float = 40) -> tuple[int, str]:
    executable = cli_path()
    entry = ([sys.executable, "-m", "scripts.kaggle_output"]
             if args[:2] == ("kernels", "output") else [str(executable)])
    command = [*entry, *args]
    result = subprocess.run(  # nosec B603
        command, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, check=False, cwd=ROOT,
    )
    return result.returncode, redact(result.stdout + result.stderr)


def parse_status(code: int, output: str) -> str:
    text = output.lower()
    if re.search(r"\b(quota|resource_exhausted|resource exhausted)\b", text):
        return "quota"
    if code:
        if re.search(r"\b404\b|kernel not found", text):
            return "missing"
        raise RuntimeError(f"Không đọc được status Kaggle. {output.strip()}")
    found = re.search(r'has status ["\x27](?:kernelworkerstatus\.)?([a-z_]+)', text)
    if not found:
        raise RuntimeError(f"Không nhận diện được phản hồi status. {output.strip()}")
    status = found[1]
    if status in ACTIVE:
        return status
    if status in {"completed", "complete"}:
        return "complete"
    if status in {"canceled", "cancelled", "cancel", "cancel_acknowledged"}:
        return "cancel"
    if status in {"failed", "error"}:
        return "error"
    raise RuntimeError(f"Status Kaggle không được hỗ trợ: {status}")


def state_path() -> Path:
    return ROOT / "data/pipeline_state.json"


def load_state() -> dict[str, Any]:
    path = state_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def save_state(state: dict[str, Any]) -> None:
    update_state(state_path(), {"kaggle": state["kaggle"]})


def make_plan(settings: dict[str, Any], experiments: list[str], smoke: bool,
              parent: dict[str, Any] | None) -> dict[str, Any]:
    pipeline = yaml.safe_load((ROOT / "configs/pipeline.yaml").read_text(encoding="utf-8"))
    git = shutil.which("git")
    if git is None:
        raise ValueError("Cần Git để ghi xuất xứ kernel")
    revision = subprocess.run(  # nosec B603
        [git, "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
        text=True, timeout=10, check=True,
    ).stdout.strip()
    training = {key: settings[key] for key in (
        "epochs", "patience", "batch", "workers", "imgsz", "session_seconds", "finalize_seconds",
    )}
    training.update(seed=int(pipeline["seed"]), hands=settings["enable_hands"],
                    dataset=settings["dataset"], experiments=experiments, smoke=smoke)
    if "E3" in experiments:
        training["session_seconds"] = min(training["session_seconds"], 1800)
        training["finalize_seconds"] = min(training["finalize_seconds"], training["session_seconds"] // 3)
    if experiments == ["E3"] and not smoke and "yolo26_trial" in settings:
        trial = settings["yolo26_trial"]
        if not isinstance(trial, dict) or any(
            type(trial.get(key)) is not int or trial[key] <= 0 for key in ("images_per_split", "epochs", "imgsz")
        ):
            raise ValueError("Cấu hình yolo26_trial không hợp lệ")
        training.update(sample_limit=trial["images_per_split"], epochs=trial["epochs"], imgsz=trial["imgsz"])
        if trial.get("focus_ppe") is True:
            training["focus_ppe"] = True
    if settings.get("legacy_ppe"):
        training.update(legacy_ppe=LEGACY_PPE_DATASET, sample_limit=900, epochs=20, imgsz=512)
    if settings.get("initial_checkpoint"):
        initial = settings["initial_checkpoint"]
        training.update(initial_run=initial["run_id"], initial_kernel=initial["kernel"],
                        initial_hash=initial["training_hash"], sample_limit=1100, epochs=12,
                        imgsz=640, patience=8)
    if settings.get("seed_weights"):
        training.update(seed_weights=settings["seed_weights"], legacy_ppe=ORIGINAL_PPE_DATASET,
                        preserve_seed_head=True,
                        sample_limit=1100, repeat_vests=165, epochs=8, imgsz=640, patience=5)
    if settings.get("four_class"):
        training.update(four_class=True, legacy_ppe=FOUR_CLASS_PPE_DATASET,
                        sample_limit=1800, repeat_vests=0, epochs=6, patience=4)
    fingerprint = hashlib.sha256(json.dumps(training, sort_keys=True).encode())
    for source in UPLOAD_FILES:
        fingerprint.update((ROOT / source).read_bytes())
    fingerprint.update((ROOT / "configs/kaggle.yaml").read_bytes())
    training_hash = fingerprint.hexdigest()
    if parent and parent["training_hash"] != training_hash:
        raise ValueError("Cấu hình hoặc mã huấn luyện đã đổi; không nối checkpoint cũ")
    run_id = uuid4().hex[:12]
    slug = f"{settings['slug'][:26]}-{'smoke-' if smoke else ''}{run_id}"
    return {**training, "training_hash": training_hash,
            "kernel": f"{settings['owner']}/{slug}", "commit": revision,
            "run_id": run_id, "synthetic": False,
            "parent": parent["run_id"] if parent else None,
            "parent_kernel": parent["kernel"] if parent else None}


def log_failure(job: dict[str, Any], message: str) -> None:
    log_dir = ROOT / "data/cloud_results" / job["run_id"] / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "status.log").write_text(redact(message), encoding="utf-8")
    if job["status"] == "error":
        _, logs = call_cli("kernels", "logs", job["kernel"], timeout=40)
        (log_dir / "kernel.log").write_text(logs, encoding="utf-8")


def status(job: dict[str, Any], state: dict[str, Any]) -> str:
    code, response = call_cli("kernels", "status", job["kernel"])
    # Kaggle can hide a never-submitted slug behind a permissions response.
    hidden_new_kernel = (code and not job.get("push_attempts")
                         and job["status"] in {"prepared", "missing"}
                         and "permission 'kernels.get' was denied" in response.lower())
    value = "missing" if hidden_new_kernel else parse_status(code, response)
    job["status"] = value
    save_state(state)
    print(f"{job['kernel']} {value}")
    if value in {"error", "cancel", "quota"}:
        log_failure(job, response)
    return value


def submit(job: dict[str, Any], state: dict[str, Any], settings: dict[str, Any]) -> None:
    attempts = job.get("push_attempts", 0)
    if attempts >= 3 or (attempts and time.time() - job["last_push_at"] < 120):
        raise RuntimeError("Push chưa xác nhận. Đợi Kaggle cập nhật status hoặc xem log")
    target = ROOT / "dist/kaggle_kernel" / job["run_id"]
    bundle(job["plan"], target)
    job["status"] = "submitting"
    job["push_attempts"] = attempts + 1
    job["last_push_at"] = time.time()
    save_state(state)
    code, output = call_cli("kernels", "push", "-p", str(target),
                            "--timeout", str(job["plan"]["session_seconds"]),
                            "--accelerator", settings["accelerator"], timeout=120)
    if code:
        job["status"] = "quota" if re.search(r"\bquota\b", output, re.IGNORECASE) else "submission_unknown"
        save_state(state)
        log_failure(job, output)
        raise RuntimeError("Push chưa được xác nhận. Lần tiếp theo đối chiếu status trước")
    version = re.search(r"\bversion\s+(\d+)\b", output, flags=re.IGNORECASE)
    job["version"] = int(version[1]) if version else None
    job["status"] = "submitted"
    save_state(state)


def wait(job: dict[str, Any], state: dict[str, Any], seconds: int) -> str:
    deadline = time.monotonic() + seconds
    delay = 5.0
    for _ in range(40):
        if time.monotonic() + 40 > deadline:
            break
        value = status(job, state)
        if value in TERMINAL:
            return value
        time.sleep(min(delay, max(0, deadline - time.monotonic())))
        delay = min(45, delay * 1.5)
    job["status"] = "poll_timeout"
    save_state(state)
    print("Hết cửa sổ theo dõi cục bộ. Dùng --status hoặc --fetch để tiếp tục")
    return "poll_timeout"


def check_download_size(ref: str) -> None:
    code, response = call_cli("kernels", "files", ref, "--format", "json", "--page-size", "200")
    if code or not response.lstrip().startswith("["):
        raise RuntimeError("Không xác minh được dung lượng toàn bộ output Kaggle")
    files = json.loads(response)
    matches = [item for item in files if re.fullmatch(OUTPUT_FILTER, item["name"])
               or ("/" not in item["name"] and any(
                   re.fullmatch(OUTPUT_FILTER, f"safegate-results/{prefix}{item['name']}")
                   for prefix in ("", "E1/", "E2/", "E3/")))]
    if not matches or any(type(item["size"]) is not int or item["size"] < 0 for item in matches):
        raise ValueError("Danh sách output không đủ tên hoặc kích thước")
    if sum(item["size"] for item in matches) > MAX_BYTES:
        raise ValueError("Output Kaggle vượt giới hạn tải 2 GB")


def fetch(job: dict[str, Any], state: dict[str, Any]) -> None:
    target = ROOT / "data/cloud_results" / job["run_id"]
    target.mkdir(parents=True, exist_ok=True)
    final = target / "safegate-results"
    if final.is_dir() and job.get("imported"):
        verify_results(final)
        job["status"] = "imported"
        save_state(state)
        return
    if not final.is_dir():
        stage = target / f"download-{uuid4().hex}"
        stage.mkdir()
        ref = job["kernel"]
        if job.get("version"):
            ref = f"{ref}/{job['version']}"
        check_download_size(ref)
        code, output = call_cli(
            "kernels", "output", ref, "-p", str(stage), "-q",
            "--file-pattern", OUTPUT_FILTER,
            timeout=240,
        )
        if code:
            log_failure(job, output)
            raise RuntimeError("Tải output thất bại. Có thể thử lại --fetch")
        downloaded = stage / "safegate-results"
        manifest = verify_results(downloaded)
        if any(manifest.get(key) != job["plan"][key]
               for key in ("run_id", "kernel", "commit", "training_hash", "experiments")):
            raise ValueError("Output không thuộc phiên đã gửi")
        downloaded.rename(final)
    remaining = subprocess.run(  # nosec B603
        [sys.executable, str(ROOT / "scripts/import_results.py"), str(final),
         "--run-id", job["run_id"]],
        cwd=ROOT, timeout=650, check=False,
    )
    if remaining.returncode:
        raise RuntimeError("Bộ nhập đã dừng, xem report cục bộ")
    job["status"] = "imported"
    job["imported"] = True
    save_state(state)


def new_job(plan: dict[str, Any]) -> dict[str, Any]:
    return {"run_id": plan["run_id"], "kernel": plan["kernel"], "status": "prepared",
            "plan": plan}


def run(args: argparse.Namespace) -> int:
    settings = config(args.config, dry_run=args.dry_run)
    experiments = args.experiments.split(",")
    if set(experiments) - KAGGLE_MODELS.keys() or len(set(experiments)) != len(experiments):
        raise ValueError("Dùng --experiments với E1, E2 hoặc E3 (YOLO26n)")
    if args.smoke and args.resume_chain:
        raise ValueError("Smoke không dùng checkpoint từ phiên thật")
    experiments.sort()
    four_class = getattr(args, "four_class", False)
    if four_class and not getattr(args, "fine_tune_seed", None):
        raise ValueError("--four-class yêu cầu --fine-tune-seed")
    if seed_record := getattr(args, "fine_tune_seed", None):
        if experiments != ["E3"] or args.smoke or getattr(args, "fine_tune_legacy", False):
            raise ValueError("--fine-tune-seed yêu cầu E3 và một checkpoint YOLO26n")
        record = json.loads(seed_record.read_text(encoding="utf-8"))
        weights_folder = "ppe_train_yolo26n" if four_class else "ppe_train_yl26n"
        weights = ROOT / "data/kaggle_results" / weights_folder / "best.pt"
        if (record["file"] != weights.relative_to(ROOT).as_posix() or record["architecture"] != "yolo26n"
                or record["bytes"] != weights.stat().st_size or record["sha256"] != digest(weights)):
            raise ValueError("Checkpoint người dùng không khớp hồ sơ SHA-256")
        sha = record["sha256"]
        settings["seed_weights"] = {"sha256": sha, "bytes": record["bytes"],
                                    "dataset": f"{settings['owner']}/safegate-ppe-seed-{sha[:12]}"}
        settings["four_class"] = four_class
        args.legacy_ppe = True
    if getattr(args, "fine_tune_legacy", False):
        if experiments != ["E3"] or args.smoke:
            raise ValueError("--fine-tune-legacy yêu cầu E3 và phiên dữ liệu thật")
        from scripts.import_results import verify_run

        initial_run = "46f6853ef5bb"
        package = ROOT / "data/cloud_results" / initial_run / "safegate-results"
        if not package.is_dir():
            raise ValueError("Cần tải phiên 46f6853ef5bb bằng --legacy-ppe --fetch")
        initial = verify_run(package, ROOT, initial_run)
        if initial.get("legacy_ppe") != LEGACY_PPE_DATASET or not initial["results"]["E3"]["completed"]:
            raise ValueError("Cần checkpoint PPE cũ đã huấn luyện xong")
        settings["initial_checkpoint"] = initial
        args.legacy_ppe = True
    if args.legacy_ppe:
        if experiments != ["E3"]:
            raise ValueError("--legacy-ppe chỉ hỗ trợ E3")
        settings["legacy_ppe"] = True
    if args.dry_run:
        plan = make_plan(settings, experiments, args.smoke, None)
        target = ROOT / "dist/kaggle_kernel" / plan["run_id"]
        bundle(plan, target)
        print(f"Gói đã tạo: {target}")
        return 0
    cli_path()
    if not has_auth():
        raise ValueError("Chưa có xác thực Kaggle. Xem docs/KAGGLE_TRAINING.md")
    key = f"{settings['owner']}/{settings['slug']}-{','.join(experiments)}-{args.smoke}"
    if experiments == ["E3"] and not args.smoke and settings.get("yolo26_trial", {}).get("focus_ppe") is True:
        key += "-ppe-focus"
    if args.legacy_ppe:
        key += "-legacy"
    if settings.get("initial_checkpoint"):
        key += "-finetune"
    if settings.get("seed_weights"):
        key += "-seed-head-" + settings["seed_weights"]["sha256"][:12]
    with FileLock(str(ROOT / "data/.kaggle_train.lock"), timeout=2):
        return run_campaign(args, key, settings, experiments)


def run_campaign(args: argparse.Namespace, key: str, settings: dict[str, Any],
                 experiments: list[str]) -> int:
    state = load_state()
    jobs = state.setdefault("kaggle", {}).setdefault(key, [])
    if not jobs and (args.status or args.fetch or args.resume_chain or args.retry):
        raise ValueError("Chưa có phiên đã ghi trong pipeline_state.json")
    if jobs:
        job = jobs[-1]
        current = status(job, state)
        if args.status:
            return 0 if current not in {"error", "cancel", "quota", "missing"} else 2
        if current == "complete":
            fetch(job, state)
            if args.fetch or not args.resume_chain:
                return 0
            parent = job["plan"]
            path = ROOT / "data/cloud_results" / job["run_id"] / "safegate-results"
            manifest = verify_results(path)
            if all(run["completed"] for run in manifest["results"].values()):
                print("Đã hoàn tất các thí nghiệm trong chuỗi")
                return 0
            if len(jobs) >= settings["max_chain_runs"]:
                raise ValueError("Chuỗi đã đến giới hạn số phiên")
            jobs.append(new_job(make_plan(settings, experiments, args.smoke, parent)))
            save_state(state)
            job = jobs[-1]
            current = status(job, state)
        elif args.retry and current in {"error", "cancel", "quota"}:
            attempt = job.get("retry_count", 0) + 1
            if attempt > 3:
                raise ValueError("Đã đạt giới hạn ba lần thử lại sau lỗi Kaggle")
            source_id = job["plan"].get("parent")
            parent = next((old["plan"] for old in jobs if old["run_id"] == source_id), None)
            job = new_job(make_plan(settings, experiments, args.smoke, parent))
            job["retry_count"] = attempt
            jobs.append(job)
            save_state(state)
            current = status(job, state)
    else:
        job = new_job(make_plan(settings, experiments, args.smoke, None))
        jobs.append(job)
        save_state(state)
        current = status(job, state)

    if args.fetch:
        print("Output chưa sẵn sàng")
        return 2
    if current == "missing":
        submit(job, state, settings)
    elif current not in ACTIVE:
        print("Kaggle kết thúc bất thường. Xem logs và docs/KAGGLE_TRAINING.md")
        return 2
    if wait(job, state, settings["poll_seconds"]) == "complete":
        fetch(job, state)
        return 0
    return 2


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=ROOT / "configs/kaggle.yaml")
    parser.add_argument("--experiments", default="E3")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--legacy-ppe", action="store_true")
    parser.add_argument("--fine-tune-legacy", action="store_true")
    parser.add_argument("--fine-tune-seed", type=Path)
    parser.add_argument("--four-class", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--resume-chain", action="store_true")
    mode.add_argument("--retry", action="store_true")
    args = parser.parse_args()
    try:
        return run(args)
    except (TypeError, ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(redact(str(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
