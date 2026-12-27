import pytest

from safegate.core.gate import GateEngine
from safegate.core.geometry import Box, Point, crossed_line, direction
from safegate.core.ppe import Detection, infer_ppe
from safegate.core.rules import evaluate_rule
from safegate.core.voting import TemporalVoter


def test_box_overlap_and_line_crossing() -> None:
    person = Box(0, 0, 100, 200)
    assert person.intersection_over_area(Box(0, 0, 100, 60)) == 0.3
    start, end = Point(0, 50), Point(100, 50)
    assert crossed_line(Point(50, 20), Point(50, 80), start, end)
    assert direction(Point(50, 20), Point(50, 80), start, end) == "entering"


def test_crossing_outside_finite_segment_is_false() -> None:
    start, end = Point(0, 50), Point(100, 50)
    assert not crossed_line(Point(150, 20), Point(150, 80), start, end)


def test_spatial_ppe_inference() -> None:
    person = Box(0, 0, 100, 200)
    detections = [
        Detection("head", Box(25, 15, 75, 55)),
        Detection("hardhat", Box(20, 5, 80, 45)),
        Detection("safety-vest", Box(15, 45, 85, 130)),
    ]
    result = infer_ppe(person, detections, ["hardhat", "safety-vest", "gloves"])
    assert result == {"hardhat": "present", "safety-vest": "present", "gloves": "missing"}


def test_hardhat_is_unknown_when_head_is_occluded() -> None:
    person = Box(0, 0, 100, 200)
    assert infer_ppe(person, [], ["hardhat"]) == {"hardhat": "unknown"}


def test_hardhat_in_person_upper_region_but_outside_head_is_missing() -> None:
    person = Box(0, 0, 100, 200)
    detections = [
        Detection("head", Box(20, 10, 45, 45)),
        Detection("hardhat", Box(50, 20, 95, 62)),
    ]
    assert infer_ppe(person, detections, ["hardhat"]) == {"hardhat": "missing"}


def test_temporal_vote_requires_minimum_observations() -> None:
    voter = TemporalVoter(window_size=5, vote_ratio=0.6, min_observations=3)
    assert voter.update(1, {"hardhat": "missing"})["hardhat"] == "unknown"
    voter.update(1, {"hardhat": "missing"})
    result = voter.update(1, {"hardhat": "missing"})
    assert result["hardhat"] == "missing"


def test_rule_severity_and_no_alert_for_complete_ppe() -> None:
    required = ["hardhat", "safety-vest", "gloves"]
    complete = evaluate_rule(required, {item: "present" for item in required})
    assert complete.severity == "ok"
    assert not complete.should_alert
    violation = evaluate_rule(required, {"hardhat": "missing", "safety-vest": "missing", "gloves": "present"})
    assert violation.severity == "critical"
    assert violation.should_alert


def test_conflicting_observations_leave_gate_crossing_uncertain() -> None:
    voter = TemporalVoter(window_size=8, vote_ratio=.6, min_observations=5)
    engine = GateEngine(Point(0, 50), Point(100, 50), ["hardhat", "safety-vest"], voter=voter)
    for y, vest in zip((20, 23, 27, 33, 40, 60), ("present", "missing") * 3, strict=True):
        event = engine.update(1, Point(50, y), {"hardhat": "present", "safety-vest": vest})
    assert voter.current(1) == {"hardhat": "present", "safety-vest": "unknown"}
    assert event is not None and event.decision.severity == "uncertain"
    assert not event.decision.should_alert


def test_visible_ppe_majority_survives_intermittent_detector_misses() -> None:
    voter = TemporalVoter(window_size=10, vote_ratio=.6, min_observations=5)
    for state in ["present"] * 8 + ["missing"] * 2:
        states = voter.update(1, {"safety-vest": state})
    assert states == {"safety-vest": "present"}


def test_gate_emits_one_event_on_allowed_crossing() -> None:
    engine = GateEngine(
        line_start=Point(0, 50), line_end=Point(100, 50),
        required_ppe=["hardhat"],
    )
    states = {"hardhat": "missing"}
    event = None
    for y in (20, 30, 40, 45, 60, 70):
        current = engine.update(7, Point(50, y), states)
        if current is not None:
            event = current
    assert event is not None
    assert event.track_id == 7
    assert event.decision.missing == ("hardhat",)
    assert engine.update(7, Point(50, 80), states) is None


@pytest.mark.parametrize("current_head", ["unknown", "present"])
def test_crossing_does_not_alert_on_a_stale_missing_vote(current_head) -> None:
    engine = GateEngine(Point(0, 50), Point(100, 50), ["hardhat"])
    for y in (10, 20, 30, 40, 45):
        assert engine.update(1, Point(50, y), {"hardhat": "missing"}) is None
    event = engine.update(1, Point(50, 60), {"hardhat": current_head})
    assert event is not None and event.decision.severity == "uncertain"
    assert not event.decision.should_alert


def test_gate_ignores_wrong_direction() -> None:
    engine = GateEngine(
        line_start=Point(0, 50), line_end=Point(100, 50),
        required_ppe=["hardhat"], allowed_direction="entering",
    )
    event = None
    for y in (80, 70, 60, 40, 30):
        event = engine.update(8, Point(50, y), {"hardhat": "missing"})
    assert event is None


def test_exit_does_not_consume_the_next_entry() -> None:
    engine = GateEngine(Point(0, 50), Point(100, 50), ["hardhat"])
    events = [engine.update(1, Point(50, y), {"hardhat": "missing"})
              for y in (80, 75, 70, 60, 40, 30, 60)]
    assert all(event is None for event in events[:-1])
    entry = events[-1]
    assert entry is not None
    assert entry.direction == "entering"
    assert entry.decision.should_alert


def test_line_dead_band_uses_pixel_distance() -> None:
    start, end = Point(0, 50), Point(100, 50)
    assert not crossed_line(Point(10, 49), Point(10, 51), start, end, dead_band=2)


def test_geometry_rejects_degenerate_line_and_handles_zero_area_box() -> None:
    point = Point(10, 10)
    with pytest.raises(ValueError, match="non-zero length"):
        crossed_line(Point(0, 0), Point(20, 20), point, point)
    assert Box(0, 0, 0, 20).intersection_over_area(Box(0, 0, 10, 20)) == 0
    assert not crossed_line(Point(20, 3), Point(50, 3), Point(0, 10), Point(100, 10))


def test_gate_detects_slow_crossing_through_dead_band() -> None:
    engine = GateEngine(Point(0, 50), Point(100, 50), ["hardhat"], dead_band=5)
    events = [engine.update(1, Point(50, y), {"hardhat": "missing"})
              for y in (36, 40, 44, 48, 50, 54, 56, 54, 44, 56)]
    crossing = events[6]
    assert crossing is not None
    assert crossing.decision.missing == ("hardhat",)
    assert sum(event is not None for event in events) == 1


def test_gate_rejects_zero_length_line() -> None:
    engine = GateEngine(Point(0, 0), Point(0, 0), [])
    with pytest.raises(ValueError, match="non-zero length"):
        engine.update(1, Point(1, 1), {})


@pytest.mark.parametrize("window,ratio,minimum", [(0, 0.6, 1), (3, 1.1, 2), (3, 0.6, 4)])
def test_voter_rejects_invalid_configuration(window: int, ratio: float, minimum: int) -> None:
    with pytest.raises(ValueError):
        TemporalVoter(window_size=window, vote_ratio=ratio, min_observations=minimum)
