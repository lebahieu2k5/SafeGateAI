from types import SimpleNamespace

import numpy as np
import pytest

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.vision.detector import PersonDetection
from safegate.vision.limb_ppe import LimbPPE, limb_regions
from safegate.vision.ppe_warnings import PersonWarning, WarningTracker, ppe_states


def person():
    return PersonDetection(Box(20, 10, 180, 290), .9, (
        Detection("visible-gloves", Box(25, 100, 65, 140)),
        Detection("visible-gloves", Box(130, 100, 170, 140)),
        Detection("visible-boots", Box(40, 240, 80, 280)),
        Detection("visible-boots", Box(120, 240, 160, 280)),
    ))


def adapter(detections):
    result = LimbPPE.__new__(LimbPPE)
    result.detector = SimpleNamespace(detect=lambda *a, **kw: detections)
    return result


def test_visible_limbs_without_equipment_are_missing_but_occlusion_is_unknown():
    _, people = adapter([]).predictions(np.zeros((300, 200, 3)), [person()])
    assert ppe_states(people[0], pose=True)["gloves"] == "missing"
    assert ppe_states(people[0], pose=True)["boots"] == "missing"
    hidden = PersonDetection(Box(20, 10, 180, 290), .9, ())
    _, people = adapter([]).predictions(np.zeros((300, 200, 3)), [hidden])
    assert ppe_states(people[0], pose=True)["gloves"] == "unknown"
    assert ppe_states(people[0], pose=True)["boots"] == "unknown"


def test_both_sides_need_equipment_to_confirm_present():
    detections = [Detection("gloves", box, .9) for box in (Box(25, 100, 65, 140), Box(130, 100, 170, 140))]
    _, people = adapter(detections).predictions(np.zeros((300, 200, 3)), [person()])
    assert ppe_states(people[0], pose=True)["gloves"] == "present"
    _, people = adapter(detections[:1]).predictions(np.zeros((300, 200, 3)), [person()])
    assert ppe_states(people[0], pose=True)["gloves"] == "missing"


def test_ambiguous_equipment_cannot_make_two_people_compliant_or_missing():
    detections = [Detection("gloves", Box(25, 100, 65, 140), .9)]
    _, people = adapter(detections).predictions(np.zeros((300, 200, 3)), [person(), person()])
    assert all(ppe_states(p, pose=True)["gloves"] == "unknown" for p in people)


def test_pose_regions_keep_only_clear_in_frame_hands_and_feet():
    points = [[0., 0., 0.] for _ in range(17)]
    for i, x, y in ((9, 45, 120), (10, 150, 120), (15, 60, 260), (16, 140, 260)):
        points[i] = [x, y, .95]
    assert len(limb_regions(Box(20, 10, 180, 290), points, 200, 300)) == 4
    points[9][2] = .1
    assert sum(r.label == "visible-gloves" for r in limb_regions(Box(20, 10, 180, 290), points, 200, 300)) == 1
    points[15][1] = 299
    assert sum(r.label == "visible-boots" for r in limb_regions(Box(20, 10, 180, 290), points, 200, 300)) == 1


def test_stream_limb_warning_requires_five_observations():
    tracker = WarningTracker(video_file=True)
    warning = PersonWarning(PersonDetection(Box(.1, .1, .5, .9), .9, ()),
                            {"hardhat": "unknown", "safety-vest": "unknown", "gloves": "missing", "boots": "unknown"})
    for i in range(4):
        assert tracker.update([warning], i * .2)[0].states["gloves"] == "unknown"
    assert tracker.update([warning], .8)[0].states["gloves"] == "missing"


def test_weak_equipment_evidence_prevents_missing_warning():
    _, people = adapter([Detection("gloves", Box(25, 100, 65, 140), .3)]).predictions(
        np.zeros((300, 200, 3)), [person()],
    )
    assert ppe_states(people[0], pose=True)["gloves"] == "unknown"


def test_frame_api_payload_keeps_new_ppe_states_and_regions():
    from safegate.vision.media_export import inspection_data
    from safegate.vision.media_web import FrameDetector

    detector = FrameDetector.__new__(FrameDetector)
    limb = adapter([])
    detector.combined = SimpleNamespace(
        limb_ppe=limb, predictions=lambda *a, **kw: ([], [person()]), confidence=.35,
    )
    result = detector.inspect_frame(np.zeros((300, 200, 3)), .35, still=True)
    payload = inspection_data(result, result.people)
    assert payload["people"][0]["states"]["gloves"] == "missing"
    assert payload["people"][0]["states"]["boots"] == "missing"
    assert set(payload["people"][0]["regions"]) >= {"gloves", "boots"}


def test_single_visible_bare_hand_can_be_missing():
    one_hand = PersonDetection(person().box, .9, person().detections[:1])
    _, people = adapter([]).predictions(np.zeros((300, 200, 3)), [one_hand])
    assert ppe_states(people[0], pose=True)["gloves"] == "missing"


def test_single_gloved_hand_does_not_confirm_hidden_hand_compliant():
    one_hand = PersonDetection(person().box, .9, person().detections[:1])
    _, people = adapter([Detection("gloves", Box(25, 100, 65, 140), .9)]).predictions(
        np.zeros((300, 200, 3)), [one_hand],
    )
    assert ppe_states(people[0], pose=True)["gloves"] == "unknown"


def test_pose_keeps_one_clear_wrist_without_requiring_other_wrist():
    points = [[0., 0., 0.] for _ in range(17)]
    points[9] = [45., 120., .95]
    regions = limb_regions(person().box, points, 200, 300)
    assert len(regions) == 1
    assert regions[0].label == "visible-gloves"


def test_single_hand_missing_still_requires_five_stream_observations():
    one_hand = PersonDetection(Box(.1, .1, .5, .9), .9, (
        Detection("visible-gloves", Box(.15, .3, .25, .4)),
    ))
    _, people = adapter([]).predictions(np.zeros((300, 200, 3)), [one_hand])
    warning = PersonWarning(people[0], ppe_states(people[0], pose=True))
    tracker = WarningTracker(video_file=True)
    for i in range(4):
        assert tracker.update([warning], i * .2)[0].states["gloves"] == "unknown"
    assert tracker.update([warning], .8)[0].states["gloves"] == "missing"


@pytest.mark.parametrize("index", [15, 16])
def test_pose_keeps_either_single_visible_ankle(index):
    points = [[0., 0., 0.] for _ in range(17)]
    points[index] = [60., 260., .95]
    regions = limb_regions(person().box, points, 200, 300)
    assert len(regions) == 1
    assert regions[0].label == "visible-boots"


@pytest.mark.parametrize(("confidence", "expected"), [(None, "missing"), (.9, "unknown"), (.3, "unknown")])
def test_single_visible_foot_is_missing_only_without_boot_evidence(confidence, expected):
    foot = person().detections[2]
    one_foot = PersonDetection(person().box, .9, (foot,))
    detections = [] if confidence is None else [Detection("boots", foot.box, confidence)]
    _, people = adapter(detections).predictions(np.zeros((300, 200, 3)), [one_foot])
    assert ppe_states(people[0], pose=True)["boots"] == expected


def test_single_foot_warning_requires_five_votes_and_clears_when_unobserved():
    foot = PersonDetection(Box(.1, .1, .5, .9), .9, (
        Detection("visible-boots", Box(.15, .7, .25, .8)),
    ))
    _, people = adapter([]).predictions(np.zeros((300, 200, 3)), [foot])
    warning = PersonWarning(people[0], ppe_states(people[0], pose=True))
    tracker = WarningTracker(video_file=True)
    for i in range(4):
        assert tracker.update([warning], i * .2)[0].states["boots"] == "unknown"
    assert tracker.update([warning], .8)[0].states["boots"] == "missing"
    hidden = PersonWarning(foot, {"hardhat": "unknown", "safety-vest": "unknown", "boots": "unknown"})
    assert tracker.update([hidden], 1.)[0].states["boots"] == "unknown"


def test_two_feet_require_two_boots_and_ambiguous_single_foot_stays_unknown():
    boots = [Detection("boots", d.box, .9) for d in person().detections[2:]]
    _, people = adapter(boots).predictions(np.zeros((300, 200, 3)), [person()])
    assert ppe_states(people[0], pose=True)["boots"] == "present"
    _, people = adapter(boots[:1]).predictions(np.zeros((300, 200, 3)), [person()])
    assert ppe_states(people[0], pose=True)["boots"] == "missing"
    one_foot = PersonDetection(person().box, .9, person().detections[2:3])
    _, people = adapter(boots[:1]).predictions(np.zeros((300, 200, 3)), [one_foot, one_foot])
    assert all(ppe_states(p, pose=True)["boots"] == "unknown" for p in people)


@pytest.mark.parametrize("kind,index", [("gloves", 0), ("boots", 2)])
def test_oversized_ppe_box_covering_limb_is_not_displayed_as_equipment(kind, index):
    subject = PersonDetection(person().box, .9, person().detections[index:index + 1])
    anchor = subject.detections[0].box
    giant = Box(0, anchor.y1 - 60, 200, anchor.y2 + 60)
    boxes, people = adapter([Detection(kind, giant, .95)]).predictions(np.zeros((400, 200, 3)), [subject])
    assert boxes == []
    assert ppe_states(people[0], pose=True)[kind] == "unknown"


@pytest.mark.parametrize("kind,index", [("gloves", 0), ("boots", 2)])
def test_same_limb_keeps_only_strongest_equipment_box(kind, index):
    subject = PersonDetection(person().box, .9, person().detections[index:index + 1])
    box = subject.detections[0].box
    boxes, _ = adapter([Detection(kind, box, .9), Detection(kind, box, .8)]).predictions(
        np.zeros((300, 200, 3)), [subject],
    )
    assert len(boxes) == 1
    assert boxes[0].confidence == .9