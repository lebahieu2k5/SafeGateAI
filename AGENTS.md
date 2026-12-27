# SafeGate AI

SafeGate detects missing PPE at a physical gate. The CPU demo reads a frame
with OpenCV, runs an optional Ultralytics model and a centroid tracker, then
passes PPE states through the gate, temporal voter, and rules. The local alert
adapter and SQLite store receive gate events. API and dashboard read SQLite.
`scripts/auto_pipeline.py` prepares inbox data for the GPU training workflow.

## Work from the repository root

```powershell
.\.venv\Scripts\python.exe -m pip install -e . -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest --timeout=30 --basetemp dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_pytest --cov=safegate --cov-branch
.\.venv\Scripts\python.exe -m ruff check src scripts tests dashboard.py notebooks/colab_train.py
.\.venv\Scripts\python.exe -m mypy --ignore-missing-imports src scripts
.\.venv\Scripts\python.exe -m bandit -r src scripts dashboard.py notebooks/colab_train.py
.\.venv\Scripts\python.exe scripts/auto_pipeline.py --dry-run
.\.venv\Scripts\python.exe scripts/kaggle_train.py --dry-run
```

See `docs/STATUS.md` for verified behavior and `docs/BLOCKERS.md` for known gaps.

Repeat performance measurements at least five times and report the mean,
sample standard deviation, command and inputs. Use a checked local checkpoint
for real inference and label synthetic runs. Run
`./.venv/Scripts/python.exe docs/optimize/benchmark.py after` from the root.
Compare with the baseline procedure in `docs/optimize/REPORT.md` before
claiming an improvement.

## Project rules

- Work inside `D:\hoc_sau`. Keep `data/inbox/` read-only. Resolve and check the
  destination before deleting generated files. Keep local datasets out of Git.
- Keep gold independent of training. Use the SH17 IDs from `sh17.yaml` and
  `configs/class_map.yaml`. `shoes` is never mapped to `safety-boots`. When no
  usable head is visible, hardhat is unknown. Vote over multiple observations.
- Put synthetic artifacts under `SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO` and label
  them. Record metrics only when measured, with commands and source artifacts.
- Reproduce each bug with a failing test, make a minimal fix, and rerun the
  affected test and the full suite. Use separate commits on a review branch.
  Preserve existing test expectations and document any corrections to fixtures.
- Keep jobs bounded to 30 minutes and downloads to 2 GB. Use authorized official
  sources and record third-party versions and licenses. Train on Kaggle or Colab.
- Keep secrets and private data out of logs, docs, Git and external services.
  Keep event history endpoints local during review. Record unsupported changes
  in `docs/BLOCKERS.md`, and review decisions in `docs/DECISIONS.md`.
- Kaggle runs are private and attach the official SH17 source. Gold and videos
  stay local. Verify checkums and the local run ledger before loading weights.
  Keep val and gold metrics distinct. See `docs/KAGGLE_TRAINING.md`.
