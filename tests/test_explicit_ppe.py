from types import SimpleNamespace

import numpy as np
import pytest

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.pipeline.cloud_artifacts import FOUR_CLASS_PPE_NAMES
from safegate.vision.combined_ppe import CombinedPPE, pose_regions
from safegate.vision.detector import PersonDetection
from safegate.vision.ppe_warnings import ppe_states, warning_states


@pytest.mark.parametrize(("evidence", "state", "positive_count"), [
    ([("no_helmet", .90)], "missing", 0),
    ([("no_helmet", .48)], "unknown", 0),
    ([("helmet", .92), ("no_helmet", .90)], "unknown", 0),
    ([("helmet", .92)], "present", 1),
    ([], "unknown", 0),
])
def test_four_class_head_requires_consistent_explicit_evidence(evidence, state, positive_count):
    head = Box(32, 23, 55, 55)
    person = PersonDetection(Box(20, 20, 70, 130), .9, (Detection("head", head),))
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(
        confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)),
        detect=lambda *args, **kwargs: [Detection(label, head, score) for label, score in evidence],
    )
    combined.pose_observations = lambda _, **kwargs: [person]

    boxes, people = combined.predictions(np.zeros((140, 100, 3), dtype=np.uint8))

    assert len(boxes) == positive_count
    assert ppe_states(people[0], pose=True) == {"hardhat": state, "safety-vest": "unknown"}


def test_four_class_video_does_not_count_unassigned_weak_helmets():
    combined = CombinedPPE.__new__(CombinedPPE)
    head = Box(32, 23, 55, 55)
    combined.detector = SimpleNamespace(
        confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)),
        detect=lambda *args, **kwargs: [Detection("helmet", head, .44)],
    )
    combined.pose_observations = lambda _: []
    frame = np.zeros((140, 100, 3), dtype=np.uint8)

    assert combined.predictions(frame, still=False) == ([], [])
    assert len(combined.predictions(frame, still=True)[0]) == 1


def test_current_helmet_evidence_hides_an_older_missing_warning():
    current = {"hardhat": "present", "safety-vest": "missing"}
    voted = {"hardhat": "missing", "safety-vest": "missing"}

    assert warning_states(current, voted) == {"hardhat": "unknown", "safety-vest": "missing"}
    assert warning_states(current, current) == current


@pytest.mark.parametrize(("camera", "crop_labels", "expected", "passes"), [
    (True, [("no_helmet", .65)], "missing", 2),
    (True, [("no_helmet", .65), ("helmet", .30)], "unknown", 2),
    (True, [], "unknown", 2),
    (False, [("no_helmet", .65)], "unknown", 1),
])
def test_camera_verifies_the_visible_head_when_full_frame_has_no_ppe(camera, crop_labels, expected, passes):
    frame = np.zeros((240, 220, 3), dtype=np.uint8)
    head = Box(80, 54, 140, 108)
    person = PersonDetection(Box(35, 45, 185, 240), .9, (Detection("head", head),))
    calls = []

    def detect(image, **kwargs):
        calls.append(image.shape)
        if image is frame:
            return []
        return [Detection(label, Box(33, 35, 93, 89), score) for label, score in crop_labels]

    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)), detect=detect)
    combined.pose_observations = lambda _, **kwargs: [person]

    _, people = combined.predictions(frame, camera=camera)

    assert ppe_states(people[0], pose=True)["hardhat"] == expected
    assert len(calls) == passes


@pytest.mark.parametrize(("worn", "missing", "anchor", "kind"), [
    ("helmet", "no_helmet", "head", "hardhat"),
    ("vest", "no_vest", "visible-torso", "safety-vest"),
])
def test_ambiguous_worn_box_prevents_a_missing_warning_on_either_person(worn, missing, anchor, kind):
    left, right = Box(25, 32, 60, 62), Box(55, 32, 90, 62)
    people = [PersonDetection(Box(0, 10, 105, 130), .9, (Detection(anchor, box),)) for box in (left, right)]
    candidates = [Detection(worn, Box(30, 30, 85, 60), .80), Detection(missing, Box(24, 30, 58, 62), .81)]
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)),
                                        detect=lambda *args, **kwargs: candidates)
    combined.pose_observations = lambda _: people

    boxes, result = combined.predictions(np.zeros((140, 110, 3), dtype=np.uint8))

    assert boxes == []
    assert [ppe_states(person, pose=True)[kind] for person in result] == ["unknown", "unknown"]


@pytest.mark.parametrize("has_helmet", [False, True])
@pytest.mark.parametrize("has_vest", [False, True])
def test_four_class_keeps_both_ppe_states_independent(has_helmet, has_vest):
    head, torso = Box(30, 20, 55, 43), Box(24, 48, 65, 88)
    person = PersonDetection(Box(15, 15, 75, 135), .9,
                             (Detection("head", head), Detection("visible-torso", torso)))
    detections = [Detection("helmet" if has_helmet else "no_helmet", head, .9),
                  Detection("vest" if has_vest else "no_vest", torso, .9)]
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)),
                                        detect=lambda *args, **kwargs: detections)
    combined.pose_observations = lambda _, **kwargs: [person]
    _, people = combined.predictions(np.zeros((140, 100, 3), dtype=np.uint8), still=True)
    assert ppe_states(people[0], pose=True) == {
        "hardhat": "present" if has_helmet else "missing",
        "safety-vest": "present" if has_vest else "missing",
    }

@pytest.mark.parametrize(("anchor", "label", "kind", "region", "found"), [
    ("head", "no_helmet", "hardhat", Box(80, 20, 140, 74), Box(33, 20, 93, 74)),
    ("visible-torso", "no_vest", "safety-vest", Box(70, 157, 150, 230), Box(44, 26, 124, 99)),
])
def test_camera_checks_visible_regions_when_the_crop_margin_crosses_the_frame(anchor, label, kind, region, found):
    frame = np.zeros((240, 220, 3), dtype=np.uint8)
    person = PersonDetection(Box(35, 15, 185, 240), .9, (Detection(anchor, region),))
    calls = []

    def detect(image, **kwargs):
        calls.append(image.shape)
        return [] if image is frame else [Detection(label, found, .80)]

    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)), detect=detect)
    combined.pose_observations = lambda _, **kwargs: [person]

    _, people = combined.predictions(frame, camera=True)

    assert ppe_states(people[0], pose=True)[kind] == "missing"
    assert len(calls) == 2

def test_camera_uses_the_visible_upper_chest_when_hips_are_outside_the_frame():
    person = Box(10, 20, 210, 200)
    points = [[0., 0., 0.] for _ in range(17)]
    points[5] = [37., 146., .90]
    points[6] = [183., 146., .90]

    assert not pose_regions(person, points, 220, 200)
    regions = pose_regions(person, points, 220, 200, camera=True)

    assert len(regions) == 1
    assert regions[0].label == "visible-torso"
    assert regions[0].box.y2 < 200
    assert pose_regions(person, points, 220, 175, camera=True) == []

def test_camera_can_verify_head_and_chest_with_one_crop():
    frame = np.zeros((240, 220, 3), dtype=np.uint8)
    head, chest = Box(80, 20, 140, 74), Box(70, 110, 150, 210)
    person = PersonDetection(Box(35, 15, 185, 240), .9,
                             (Detection("head", head), Detection("visible-torso", chest)))
    calls = []

    def detect(image, **kwargs):
        calls.append(image.shape)
        if image is frame:
            return []
        return [Detection("no_helmet", Box(33, 20, 93, 74), .80),
                Detection("no_vest", Box(23, 110, 103, 210), .80)]

    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)), detect=detect)
    combined.pose_observations = lambda _, **kwargs: [person]

    _, people = combined.predictions(frame, camera=True)

    assert ppe_states(people[0], pose=True) == {"hardhat": "missing", "safety-vest": "missing"}
    assert len(calls) == 2

def test_camera_matches_the_upper_head_box_when_the_face_anchor_is_taller():
    head = Box(70, 10, 150, 110)
    person = PersonDetection(Box(35, 8, 185, 240), .9, (Detection("head", head),))
    candidate = Detection("no_helmet", Box(74, 11, 153, 48), .72)
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35, names=dict(enumerate(FOUR_CLASS_PPE_NAMES)),
                                        detect=lambda *args, **kwargs: [candidate])
    combined.pose_observations = lambda _, **kwargs: [person]

    _, people = combined.predictions(np.zeros((240, 220, 3), dtype=np.uint8), camera=True)

    assert ppe_states(people[0], pose=True)["hardhat"] == "missing"

def test_camera_retains_head_anchor_when_only_the_pose_estimate_crosses_the_top():
    person = Box(25, 5, 185, 200)
    points = [[0., 0., 0.] for _ in range(17)]
    points[:3] = [[105., 54., .9], [75., 48., .9], [135., 49., .9]]

    assert not pose_regions(person, points, 220, 200)
    anchors = pose_regions(person, points, 220, 200, camera=True)
    assert [anchor.label for anchor in anchors] == ["head"]
    assert anchors[0].box.y1 == 0

    points[:3] = [[105., 24., .9], [75., 18., .9], [135., 19., .9]]
    assert not pose_regions(person, points, 220, 200, camera=True)
