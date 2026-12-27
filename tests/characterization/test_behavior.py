import json
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from safegate.alerts import LocalAlertManager
from safegate.core.gate import GateEngine
from safegate.core.geometry import Point
from safegate.core.voting import TemporalVoter


def test_ordered_gate_output_and_cooldown() -> None:
    gate = GateEngine(Point(0, 0), Point(100, 0), ["hardhat", "safety-vest"], dead_band=1)
    alerts = LocalAlertManager(sound=False, cooldown_seconds=60)
    PPE = ("hardhat", "safety-vest")
    cases = [("present", "present"), ("missing", "present"), ("present", "missing"),
             ("missing", "missing"), ("unknown", "present")]
    actual = []
    for y in (-10, -8, -6, -4, -2, 0, 2, 10, -10, 5):
        for track, case in enumerate(cases, 1):
            event = gate.update(track, Point(track * 10, y), dict(zip(PPE, case, strict=True)))
            if event:
                sent = alerts.notify(event)
                actual.append([track, event.decision.severity, list(event.decision.missing), sent])
                assert not alerts.notify(event)
    expected = json.loads(Path(__file__).with_name(
        "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO_gate.json",
    ).read_text(encoding="utf-8"))
    assert actual == expected["events"]


@given(st.lists(st.dictionaries(st.sampled_from(["helmet", "vest"]),
                                st.sampled_from(["present", "missing", "unknown", "invalid"])),
                min_size=1, max_size=35),
       st.sampled_from([.25, .5, .6, .75, 1.]))
def test_vote_matches_reference_sequence(frames, ratio) -> None:
    voter = TemporalVoter(window_size=15, vote_ratio=ratio, min_observations=3)
    for i, frame in enumerate(frames):
        expected = {}
        for label in frame:
            known = [state[label] for state in frames[max(0, i - 14):i + 1]
                     if state.get(label) in ("present", "missing")]
            expected[label] = "unknown"
            if len(known) >= 3:
                for candidate in ("missing", "present"):
                    if known.count(candidate) / len(known) >= ratio:
                        expected[label] = candidate
                        break
        assert voter.update(1, frame) == expected
