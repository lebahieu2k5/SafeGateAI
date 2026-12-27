"""SYNTHETIC - KHÔNG DÙNG CHO BÁO CÁO."""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, stdev
from time import perf_counter

import numpy as np
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from safegate.core.gate import GateEngine, GateEvent
from safegate.core.geometry import Box, Point
from safegate.core.rules import RuleDecision, evaluate_rule
from safegate.pipeline.common import SYNTHETIC_WARNING
from safegate.storage.evidence import EvidenceStore
from safegate.storage.sqlite import EventStore
from safegate.vision.detector import PersonDetection
from safegate.vision.tracker import CentroidTracker


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("baseline", "after"))
    args = parser.parse_args()
    root = Path("dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_opt_benchmark") / args.phase
    root.mkdir(parents=True, exist_ok=True)
    os.environ["SAFEGATE_DB"] = str((root / "import.db").resolve())
    from safegate.api.app import create_app

    dashboard_source = Path("dashboard.py").read_text(encoding="utf-8")
    target = root / "metrics.csv"
    values = defaultdict(list)
    for i in range(5):
        work = root / f"run-{i}"
        work.mkdir(exist_ok=True)
        db = work / "events.db"
        store = EventStore(db)
        evidence = EvidenceStore(work / "images")
        frame = np.zeros((360, 640, 3), dtype=np.uint8)
        person = PersonDetection(Box(100, 100, 140, 200), .9, ())
        track = CentroidTracker()
        gate = GateEngine(Point(0, 220), Point(640, 220), ["hardhat"])
        states = {"hardhat": "missing"}
        event = GateEvent(1, "entering", RuleDecision(("hardhat",), "warning", True))
        timings = defaultdict(float)
        for index in range(40):
            start = perf_counter()
            track.update([person])
            tracked = perf_counter()
            gate.update(1, Point(120, 190 + index), states)
            gated = perf_counter()
            evaluate_rule(["hardhat"], states)
            rules = perf_counter()
            evidence.save_frame(frame, index)
            imaged = perf_counter()
            event_id = store.save_event(event)
            store.save_alert(event_id, "local")
            stored = perf_counter()
            for name, end, begin in (
                ("tracker_ms", tracked, start), ("gate_and_vote_ms", gated, tracked),
                ("rule_only_ms", rules, gated), ("evidence_jpeg_ms", imaged, rules),
                ("sqlite_event_alert_ms", stored, imaged),
            ):
                timings[name] += (end - begin) * 1000 / 40
        store.close()
        for key, value in timings.items():
            values[key].append(value)
        with TestClient(create_app(db)) as client:
            start = perf_counter()
            for _ in range(20):
                response = client.get("/events?limit=20")
                if not response.is_success or len(response.json()) != 20:
                    raise RuntimeError("Unexpected event API response")
            values["local_api_events_ms"].append((perf_counter() - start) * 50)
        script = work / "dashboard.py"
        script.write_text(
            dashboard_source.replace('"data/safegate.db"', repr(str(db.resolve())), 1),
            encoding="utf-8",
        )
        dashboard = AppTest.from_file(str(script.resolve()), default_timeout=20)
        dashboard.run()
        start = perf_counter()
        dashboard.sidebar.text_input[0].set_value(str(db)).run()
        if dashboard.exception:
            raise RuntimeError("Unexpected dashboard error")
        values["dashboard_rerun_ms"].append((perf_counter() - start) * 1000)
        fixture = work / "fixture"
        if not fixture.exists():
            subprocess.run([sys.executable, "scripts/make_synthetic_dataset.py", "--output",
                            str(fixture), "--images", "65"], check=True, timeout=60,
                           stdout=subprocess.DEVNULL)  # nosec B603
        start = perf_counter()
        subprocess.run([sys.executable, "scripts/auto_pipeline.py", "--inbox", str(fixture / "inbox"),
                        "--mode", "auto", "--force"], check=True, timeout=120,
                       stdout=subprocess.DEVNULL)  # nosec B603
        values["pipeline_available_stages_ms"].append((perf_counter() - start) * 1000)
    (root / "raw.json").write_text(json.dumps({"warning": SYNTHETIC_WARNING, "values": values}), encoding="utf-8")
    with target.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["warning", "metric", "mean", "stdev", "runs", "command", "utc"])
        for name, samples in values.items():
            writer.writerow([SYNTHETIC_WARNING, name, mean(samples), stdev(samples), len(samples),
                             f"python docs/optimize/benchmark_synthetic.py {args.phase}",
                             datetime.now(timezone.utc).isoformat()])
    print(target, flush=True)


if __name__ == "__main__":
    main()
