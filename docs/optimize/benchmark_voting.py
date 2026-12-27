"""Compare the voter on synthetic observations and verify output parity."""
from __future__ import annotations

import argparse
import cProfile
import json
import runpy
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, stdev
from typing import Any

from safegate.core.voting import TemporalVoter


def vote(voter: Any) -> list[dict[str, str]]:
    return [
        voter.update(
            index % 4,
            {"hardhat": ("present", "missing", "unknown")[index % 3], "safety-vest": "present"},
        )
        for index in range(30_000)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline_voting_source", type=Path)
    args = parser.parse_args()
    old_voter = runpy.run_path(str(args.baseline_voting_source))["TemporalVoter"]
    assert vote(old_voter()) == vote(TemporalVoter())
    out = Path("dist/SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_opt_benchmark")
    out.mkdir(parents=True, exist_ok=True)
    voters = [("before", old_voter), ("after", TemporalVoter)]
    samples: dict[str, list[float]] = {label: [] for label, _ in voters}
    for index in range(5):
        for label, voter in voters if index % 2 == 0 else reversed(voters):
            start = time.perf_counter()
            vote(voter())
            samples[label].append((time.perf_counter() - start) * 1000)
    for label, voter in voters:
        with cProfile.Profile() as profile:
            vote(voter())
        profile.dump_stats(str(out / f"{label}-vote.prof"))
    result = {
        "warning": "SYNTHETIC - KHONG DUNG CHO BAO CAO",
        "utc": datetime.now(timezone.utc).isoformat(),
        "unit": "ms",
        "samples": samples,
    }
    (out / "voting-parity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print({label: (mean(values), stdev(values)) for label, values in samples.items()})


if __name__ == "__main__":
    main()
