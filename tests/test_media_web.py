import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from socket import socket
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.vision.combined_ppe import CombinedPPE, pose_regions
from safegate.vision.detector import PersonDetection, UltralyticsDetector
from safegate.vision.media_export import export_media
from safegate.vision.media_web import (
    MAX_JPEG_BYTES,
    FrameDetector,
    Inspection,
    create_media_app,
)
from safegate.vision.ppe_warnings import ppe_states
from scripts import run_media_web
from scripts.run_media_web import default_model

ASSETS = Path(__file__).resolve().parents[1] / "web" / "media"
BASE = "http://127.0.0.1:8765"


def test_export_invalid_image_reports_failure(tmp_path):
    source = tmp_path / "invalid.jpg"
    source.write_bytes(b"synthetic invalid image")
    output = tmp_path / "out.png"
    with pytest.raises(ValueError, match="Không đọc được ảnh"):
        export_media(source, output, lambda *_: pytest.fail("Unexpected inspection"), lambda: False)
    assert not output.exists()


def test_image_export_reports_write_failure(tmp_path, monkeypatch):
    import cv2

    source = tmp_path / "fixture.png"
    Image.new("RGB", (8, 8)).save(source)
    output = tmp_path / "out.png"
    monkeypatch.setattr(cv2, "imwrite", lambda *_: False)
    with pytest.raises(ValueError, match="Không tạo được ảnh kết quả"):
        export_media(source, output, lambda *_: Inspection([], []), lambda: False)
    assert not output.exists()


@pytest.mark.parametrize(("fps", "writer_opens", "cancel", "message"), [
    (0, True, False, "tốc độ khung hình"),
    (12, False, False, "hỗ trợ xuất video"),
    (12, True, True, "dừng xuất video"),
])
def test_video_export_releases_resources_on_early_failure(
    tmp_path, monkeypatch, fps, writer_opens, cancel, message,
):
    from unittest.mock import Mock

    import cv2
    import numpy as np

    capture = Mock()
    capture.get.return_value = fps
    capture.read.return_value = (True, np.zeros((12, 20, 3), np.uint8))
    writer = Mock()
    writer.isOpened.return_value = writer_opens
    factory = Mock(return_value=writer)
    factory.fourcc.return_value = 0
    monkeypatch.setattr(cv2, "VideoCapture", Mock(return_value=capture))
    monkeypatch.setattr(cv2, "VideoWriter", factory)
    with pytest.raises(ValueError, match=message):
        export_media(tmp_path / "input.mp4", tmp_path / "out.webm",
                     lambda *_: pytest.fail("Unexpected inspection"), lambda: cancel)
    capture.release.assert_called_once_with()
    assert writer.release.call_count == int(fps > 0)


def test_pose_marks_each_missing_item_only_when_its_region_is_visible():
    box = Box(20, 20, 140, 190)
    points = [[0., 0., 0.] for _ in range(17)]
    points[1:3] = [[70., 40., .9], [90., 40., .9]]
    points[5:7] = [[50., 70., .9], [110., 70., .9]]
    regions = {item.label: item for item in pose_regions(box, points, 200, 200)}
    head, torso = regions["head"], regions["visible-torso"]

    def states(*items):
        return ppe_states(PersonDetection(box, .9, items), pose=True)
    assert states(head, torso) == {"hardhat": "missing", "safety-vest": "missing"}
    assert states(head) == {"hardhat": "missing", "safety-vest": "unknown"}
    assert states(torso) == {"hardhat": "unknown", "safety-vest": "missing"}
    assert states(head, torso, Detection("hardhat", head.box), Detection("safety-vest", torso.box)) == {
        "hardhat": "present", "safety-vest": "present",
    }
    points[5] = [0., 0., .2]
    assert [item.label for item in pose_regions(box, points, 200, 200)] == ["head"]


@pytest.mark.parametrize(("corroborated", "vest_count", "state"), [
    (True, 1, "present"), (False, 0, "unknown"),
])
@pytest.mark.parametrize("threshold", [.06, .15, .54])
def test_pose_rechecks_weak_ppe_without_showing_background_false_hits(
    corroborated, vest_count, state, threshold,
):
    import numpy as np

    points = [[0., 0., 0.] for _ in range(17)]
    points[1:3] = [[70., 40., .9], [90., 40., .9]]
    points[5:7] = [[50., 70., .9], [110., 70., .9]]
    pose = SimpleNamespace(
        boxes=SimpleNamespace(xyxy=np.array([[20, 20, 140, 190]]), conf=np.array([.9])),
        keypoints=SimpleNamespace(data=np.array([points])),
    )
    helmet = Detection("helmet", Box(68, 21, 92, 41), .38)
    vest = Detection("safety_vest", Box(53, 67, 106, 113), .07)
    vehicle = Detection("helmet", Box(157, 50, 185, 74), .09)
    second_pass = [Detection("safety_vest", Box(55, 69, 108, 116), .31)] if corroborated else []
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.pose = SimpleNamespace(predict=lambda *a, **kw: [pose])
    combined.detector = SimpleNamespace(
        confidence=threshold,
        detect=lambda _, **kw: second_pass if kw.get("image_size") == 320 else [helmet, vest, vehicle],
    )
    boxes, people = combined.predictions(np.zeros((200, 200, 3), dtype=np.uint8))
    assert [item.label for item in boxes].count("hardhat") == 1
    assert [item.label for item in boxes].count("safety-vest") == vest_count
    assert ppe_states(people[0], pose=True) == {"hardhat": "present", "safety-vest": state}


@pytest.mark.parametrize("resolved", [True, False])
def test_wide_vest_covering_two_people_is_replaced_with_separate_vests(resolved):
    import numpy as np

    left = PersonDetection(Box(35, 44, 110, 250), .9, (
        Detection("visible-torso", Box(55, 125, 90, 152)),
    ))
    right = PersonDetection(Box(108, 24, 195, 250), .9, (
        Detection("visible-torso", Box(123, 100, 166, 130)),
    ))
    wide = Detection("safety-vest", Box(48, 96, 189, 249), .26)
    left_vest = Detection("safety-vest", Box(48, 112, 105, 249), .49)
    right_vest = Detection("safety-vest", Box(108, 96, 189, 249), .47)
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.pose_observations = lambda _: [left, right]
    def equipment(_, confidence, size):
        return [wide] if size == 416 else [left_vest, right_vest] if resolved else []

    combined.equipment = equipment

    boxes, people = combined.predictions(np.zeros((256, 256, 3), dtype=np.uint8))

    assert boxes == ([left_vest, right_vest] if resolved else [])
    assert [ppe_states(person, pose=True)["safety-vest"] for person in people] == [
        "present" if resolved else "unknown",
    ] * 2


def test_zoom_recovers_equipment_for_small_person_and_ignores_nearby_objects():
    import numpy as np

    person = PersonDetection(Box(200, 150, 240, 270), .8, (
        Detection("head", Box(213, 156, 229, 175)),
        Detection("visible-torso", Box(208, 182, 232, 217)),
    ))
    helmet = Detection("hardhat", Box(213, 150, 229, 173), .55)
    vest = Detection("safety-vest", Box(205, 180, 235, 224), .40)
    stray = Detection("hardhat", Box(195, 129, 208, 143), .85)
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.6)
    combined.pose_observations = lambda _: [person]

    def equipment(frame, confidence, size):
        if size != 256:
            return []
        assert frame.shape[:2] == (138, 58)
        return [Detection(item.label, Box(item.box.x1 - 192, item.box.y1 - 126,
                                          item.box.x2 - 192, item.box.y2 - 126), item.confidence)
                for item in (stray, helmet, vest)]

    combined.equipment = equipment
    boxes, people = combined.predictions(np.zeros((400, 400, 3), dtype=np.uint8))
    assert boxes == [helmet, vest]
    assert ppe_states(people[0], pose=True) == {"hardhat": "present", "safety-vest": "present"}


def test_tighter_crop_recovers_consistent_vest_and_keeps_tiny_head_uncertain():
    import numpy as np

    person = PersonDetection(Box(205, 140, 263, 318), .8, (
        Detection("head", Box(239, 146, 251, 159)),
        Detection("visible-torso", Box(229, 173, 251, 198)),
    ))
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.pose_observations = lambda _: [person]

    def equipment(frame, confidence, size):
        if frame.shape[:2] != (201, 88):
            return []
        return {
            192: [Detection("safety-vest", Box(22, 33, 74, 184), .22)],
            256: [Detection("safety-vest", Box(25, 38, 71, 81), .17)],
        }.get(size, [])

    combined.equipment = equipment
    boxes, people = combined.predictions(np.zeros((337, 337, 3), dtype=np.uint8))
    assert len(boxes) == 1 and boxes[0].box == Box(215, 164, 261, 207)
    assert ppe_states(people[0], pose=True) == {"hardhat": "unknown", "safety-vest": "present"}


@pytest.mark.parametrize(("mode", "flags", "code"), [
    ("warnings", [], 0),
    ("preview", [], 2),
    ("inactive", [], 2),
    ("preview", ["--no-model"], 2),
    ("warnings", ["--model", "other.pt"], 2),
    (None, [], 2),
])
def test_launch_handles_busy_port_before_loading_model(monkeypatch, capsys, mode, flags, code):
    with socket() as existing:
        existing.bind(("127.0.0.1", 0))
        existing.listen()
        port = existing.getsockname()[1]
        monkeypatch.setattr("sys.argv", ["run_media_web.py", "--port", str(port), *flags])
        monkeypatch.setattr(run_media_web, "default_model", lambda *_: pytest.fail("Loaded weights"))
        monkeypatch.setattr(run_media_web, "_photo_model", lambda *_: pytest.fail("Checked weights"))
        monkeypatch.setattr(run_media_web, "running_mode", lambda _: mode, raising=False)
        assert run_media_web.main() == code
        if code == 0:
            assert f"http://127.0.0.1:{port}" in capsys.readouterr().out


def jpeg(size=(80, 60)):
    data = BytesIO()
    Image.new("RGB", size, "gray").save(data, "JPEG")
    return data.getvalue()


def test_media_page_and_video_preview_can_open_without_model():
    with TestClient(create_media_app(ASSETS), base_url=BASE) as client:
        page = client.get("/").text
        assert all(f'id="{control}"' in page for control in ("speed", "zoom-in", "zoom-out", "scan-zoom"))
        script = client.get("/assets/app.js")
        assert script.is_success and script.headers["cache-control"] == "no-cache"
        assert client.get("/api/status").json() == {"ready": False, "mode": "inactive"}
        assert client.post("/api/detect", content=jpeg()).status_code == 503
        assert client.get("/", headers={"Host": "example.org"}).status_code == 400


def test_still_image_recovers_a_vest_confirmed_at_two_scales():
    import numpy as np

    torso = Detection("visible-torso", Box(312, 150, 360, 209))
    person = PersonDetection(Box(280, 70, 410, 460), .9, (torso,))
    vest = Detection("safety-vest", Box(296, 132, 395, 280), .23)
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.pose_observations = lambda _: [person]
    combined.equipment = lambda _, confidence, size: [vest] if size in (640, 768) else []
    frame = np.zeros((512, 512, 3), dtype=np.uint8)
    assert combined.predictions(frame)[0] == []
    boxes, people = combined.predictions(frame, still=True)
    assert boxes == [vest]
    assert ppe_states(people[0], pose=True)["safety-vest"] == "present"


def test_still_image_skips_large_vest_scan_without_a_visible_torso():
    import numpy as np

    person = PersonDetection(Box(100, 60, 250, 400), .9, ())
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.pose_observations = lambda _: [person]
    sizes = []

    def equipment(frame, confidence, size):
        sizes.append(size)
        return []

    combined.equipment = equipment
    frame = np.zeros((512, 512, 3), dtype=np.uint8)
    boxes, people = combined.predictions(frame, still=True)
    assert sizes == [416]
    assert boxes == []
    assert ppe_states(people[0], pose=True)["safety-vest"] == "unknown"


@pytest.mark.parametrize("confirmed", [True, False])
def test_detail_scan_checks_small_vest_when_another_vest_is_already_detected(confirmed):
    import numpy as np

    close = PersonDetection(Box(20, 30, 155, 310), .9, (
        Detection("visible-torso", Box(55, 95, 110, 150)),
    ))
    distant_box = Box(315, 50, 335, 115)
    distant = PersonDetection(distant_box, .8, ())
    clearer = PersonDetection(distant_box, .8, (
        Detection("visible-torso", Box(319, 67, 332, 82)),
    ))
    near_vest = Detection("safety-vest", Box(46, 90, 130, 170), .80)
    far_vest = Detection("safety-vest", Box(318, 66, 333, 86), .20)
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.pose_observations = lambda _, image_size=416: [close, clearer if image_size > 416 else distant]
    combined.crop_equipment = lambda *args: []
    def equipment(frame, confidence, size):
        return [near_vest, far_vest] if size == 640 or (confirmed and size == 768) else [near_vest]

    combined.equipment = equipment
    frame = np.zeros((360, 400, 3), dtype=np.uint8)

    boxes, people = combined.predictions(frame, still=True)
    assert boxes == [near_vest]
    assert ppe_states(people[1], pose=True)["safety-vest"] == "unknown"
    boxes, people = combined.predictions(frame, still=True, detailed=True)
    assert boxes == ([near_vest, far_vest] if confirmed else [near_vest])
    assert ppe_states(people[1], pose=True)["safety-vest"] == ("present" if confirmed else "unknown")


def test_detailed_image_checks_more_people_without_changing_video_crop_limit():
    import numpy as np

    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.equipment = lambda *args: []
    combined.pose_observations = lambda _, image_size=416: [
        PersonDetection(Box(x, 20, x + 30, 130), .9, (Detection("head", Box(x + 8, 23, x + 22, 42)),))
        for x in (25, 80, 135, 190, 245)
    ]
    calls = []
    combined.crop_equipment = lambda frame, box, margins, confidence, size: calls.append(size) or []
    frame = np.zeros((256, 300, 3), dtype=np.uint8)
    for still, detailed, expected in [(True, False, 4), (True, True, 8), (False, True, 4)]:
        calls.clear()
        combined.predictions(frame, still=still, detailed=detailed)
        assert len(calls) == expected


@pytest.mark.parametrize("clipped", [False, True])
def test_detail_scan_recovers_only_visible_torso_from_helmet_centered_crop(clipped):
    import numpy as np

    helmet = Detection("hardhat", Box(194, 93, 210, 111), .82)
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.equipment = lambda frame, confidence, size: [helmet] if frame.shape[:2] == (512, 512) else []

    def observations(frame, image_size=416):
        if frame.shape[:2] == (512, 512):
            return []
        return [
            PersonDetection(Box(24, 4, 67, 133), .91, (
                Detection("visible-torso", Box(1 if clipped else 35, 42, 57, 68)),
            )),
        ]

    combined.pose_observations = observations
    frame = np.zeros((512, 512, 3), dtype=np.uint8)
    assert combined.predictions(frame, still=True)[1] == []
    boxes, people = combined.predictions(frame, still=True, detailed=True)
    assert boxes == [helmet]
    if clipped:
        assert people == []
        return
    assert len(people) == 1
    assert ppe_states(people[0], pose=True)["safety-vest"] == "missing"
    torso = next(item.box for item in people[0].detections if item.label == "visible-torso")
    assert torso.x1 > 180 and torso.y1 > helmet.box.y2


@pytest.mark.parametrize("agreement", [False, True])
def test_detail_scan_requires_second_pose_for_narrow_torso(agreement):
    import numpy as np

    helmet = Detection("hardhat", Box(194, 93, 210, 111), .82)
    person = PersonDetection(Box(177, 82, 231, 210), .9, (
        Detection("visible-torso", Box(196, 117, 209, 143)),
    ))
    crop_torso_x = 42 if agreement else 23
    local = PersonDetection(Box(24, 4, 67, 133), .91, (
        Detection("head", Box(42, 18, 56, 37)),
        Detection("visible-torso", Box(crop_torso_x, 42, crop_torso_x + 13, 68)),
    ))
    combined = CombinedPPE.__new__(CombinedPPE)
    combined.detector = SimpleNamespace(confidence=.35)
    combined.equipment = lambda frame, confidence, size: [helmet] if frame.shape[:2] == (512, 512) else []
    def observations(frame, image_size=416):
        return [person] if frame.shape[:2] == (512, 512) else [local, local]

    combined.pose_observations = observations
    frame = np.zeros((512, 512, 3), dtype=np.uint8)

    _, ordinary = combined.predictions(frame, still=True)
    _, detailed = combined.predictions(frame, still=True, detailed=True)
    assert ppe_states(ordinary[0], pose=True)["safety-vest"] == "unknown"
    assert ppe_states(detailed[0], pose=True)["safety-vest"] == ("missing" if agreement else "unknown")


def test_detect_api_routes_detail_scan_only_for_still_images(monkeypatch):
    model = FrameDetector.__new__(FrameDetector)
    calls = []

    def inspect_frame(frame, confidence, *, still, detailed=False):
        calls.append((still, detailed))
        return Inspection([], [])

    monkeypatch.setattr(model, "inspect_frame", inspect_frame)
    headers = {"Content-Type": "image/jpeg", "Origin": BASE}
    with TestClient(create_media_app(ASSETS, model), base_url=BASE) as client:
        for query in ("", "?scan=detail", f"?scan=detail&stream_id={uuid4()}&timestamp=0"):
            assert client.post("/api/detect" + query, content=jpeg(), headers=headers).is_success
    assert calls == [(True, False), (True, True), (False, False)]


def test_web_inspects_only_objects_with_supported_labels(monkeypatch):
    detections = [
        Detection("helmet", Box(-5, 6, 40, 32), .92),
        Detection("safety-vest", Box(20, 20, 60, 52), .81),
        Detection("person", Box(0, 0, 80, 60), .99),
        Detection("hardhat", Box(4, 5, 4, 9), .65),
    ]
    raw = SimpleNamespace(detect=lambda _: detections, associate=UltralyticsDetector.associate)
    monkeypatch.setattr("safegate.vision.media_web.UltralyticsDetector", lambda *a, **kw: raw)
    with TestClient(create_media_app(ASSETS, FrameDetector("mock")), base_url=BASE) as client:
        assert client.get("/api/status").json() == {"ready": True, "mode": "warnings"}
        headers = {"Content-Type": "image/jpeg", "Origin": BASE}
        reply = client.post("/api/detect?confidence=.6", content=jpeg(), headers=headers)
        assert reply.is_success
        first, second = reply.json()["boxes"]
        assert first["kind"] == "helmet" and first["box"][:3] == [0., .1, .5]
        assert second["kind"] == "vest" and raw.confidence == .6
        assert client.post("/api/detect", content=b"bad image", headers=headers).status_code == 422
        assert client.post("/api/detect", content=jpeg((5000, 2)), headers=headers).status_code == 422
        assert client.post("/api/detect", content=bytes(MAX_JPEG_BYTES + 1),
                           headers=headers).status_code == 413
        assert client.post("/api/detect", content=jpeg()).status_code == 415
        assert client.post("/api/detect", content=jpeg(), headers={
            **headers, "Origin": "https://example.org",
        }).status_code == 403


def test_folder_exports_png_and_playable_webm(tmp_path, monkeypatch):
    import cv2
    import numpy as np

    scan_scores = []

    def detect(_):
        scan_scores.append(raw.confidence)
        return [Detection("helmet", Box(8, 20, 40, 42), .92)]

    raw = SimpleNamespace(detect=detect)
    monkeypatch.setattr("safegate.vision.media_web.UltralyticsDetector", lambda *a, **kw: raw)
    source = tmp_path / "source.mp4"
    writer = cv2.VideoWriter(str(source), cv2.VideoWriter_fourcc(*"mp4v"), 10, (80, 60))
    assert writer.isOpened()
    try:
        for _ in range(12):
            writer.write(np.full((60, 80, 3), 120, dtype=np.uint8))
    finally:
        writer.release()

    model = FrameDetector("mock", preview_only=True)
    with TestClient(create_media_app(ASSETS, model, preview_only=True), base_url=BASE) as client:
        page = client.get("/").text
        assert "webkitdirectory" in page and 'id="folder-run"' in page
        assert 'id="folder-scan"' in page and 'id="folder-confidence"' in page
        png = client.post("/api/export?extension=jpg", content=jpeg())
        assert png.is_success and png.headers["content-type"] == "image/png"
        with Image.open(BytesIO(png.content)) as result:
            r, g, b = result.getpixel((8, 25))
            assert g > r and g > b
        scan_scores.clear()
        auto = client.post("/api/export?extension=mp4", content=source.read_bytes())
        auto_count = len(scan_scores)
        assert auto.is_success
        scan_scores.clear()
        video = client.post("/api/export?extension=mp4&scan=detail&confidence=.70", content=source.read_bytes())
        assert len(scan_scores) > auto_count
        assert set(scan_scores) == {.70}
        assert video.is_success and video.headers["content-type"] == "video/webm"
        assert 'attachment; filename="result.webm"' == video.headers["content-disposition"]
        assert client.post("/api/export?extension=txt", content=b"x").status_code == 415
        assert client.post("/api/export?extension=png", content=b"broken").status_code == 422
        assert client.post("/api/export?extension=jpg&scan=other", content=jpeg()).status_code == 422
        assert client.post("/api/export?extension=jpg", content=jpeg(), headers={
            "Origin": "http://example.org",
        }).status_code == 403

    rendered = tmp_path / "rendered.webm"
    rendered.write_bytes(video.content)
    capture = cv2.VideoCapture(str(rendered))
    try:
        count = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            count += 1
            assert int(frame[25, 8, 1]) > int(frame[25, 8, 2]) + 20
        assert count == 12
    finally:
        capture.release()


def test_web_warns_per_person_and_votes_distinct_video_frames(monkeypatch):
    detections = [
        Detection("person", Box(8, 4, 42, 58), .95),
        Detection("head", Box(17, 7, 31, 18), .92),
        Detection("safety-vest", Box(13, 14, 36, 41), .90),
        Detection("person", Box(45, 4, 76, 58), .95),
        Detection("safety-vest", Box(49, 14, 73, 41), .90),
    ]
    raw = SimpleNamespace(detect=lambda _: detections, associate=UltralyticsDetector.associate)
    monkeypatch.setattr("safegate.vision.media_web.UltralyticsDetector", lambda *a, **kw: raw)
    payload = jpeg()
    headers = {"Content-Type": "image/jpeg"}
    with TestClient(create_media_app(ASSETS, FrameDetector("mock")), base_url=BASE) as client:
        def inspect(params=None):
            reply = client.post("/api/detect", params=params, content=payload, headers=headers)
            assert reply.is_success
            person = reply.json()["people"][0]
            if person["states"]["hardhat"] == "missing":
                assert person["regions"]["hardhat"] == [17 / 80, 7 / 60, 31 / 80, 18 / 60]
                assert person["regions"]["safety-vest"][3] < person["box"][3]
            return [person["states"] for person in reply.json()["people"]]

        assert inspect() == [{"hardhat": "missing", "safety-vest": "present"},
                             {"hardhat": "unknown", "safety-vest": "present"}]
        stream = str(uuid4())
        for timestamp in [0, 0, .5, 1, 2]:
            assert inspect({"stream_id": stream, "timestamp": timestamp})[0]["hardhat"] == "unknown"
        assert inspect({"stream_id": stream, "timestamp": 2.5})[0]["hardhat"] == "missing"
        detections.pop(1)
        assert inspect({"stream_id": stream, "timestamp": 3})[0]["hardhat"] == "unknown"
        assert inspect({"stream_id": str(uuid4()), "timestamp": 7})[0]["safety-vest"] == "unknown"
        detections.pop(1)
        assert inspect()[0] == {"hardhat": "unknown", "safety-vest": "missing"}
        assert client.post("/api/detect", params={"stream_id": stream},
                           content=payload, headers=headers).status_code == 422


def test_default_webcam_model_requires_matching_local_record(tmp_path):
    root = tmp_path / "SYNTHETIC_KHONG_DUNG_CHO_BAO_CAO"
    weights = root / "data/kaggle_results/ppe_train/best.pt"
    weights.parent.mkdir(parents=True)
    weights.write_bytes(b"mock")
    config = root / "configs/media_web_model.json"
    config.parent.mkdir()
    config.write_text(json.dumps({
        "scope": "local-preview", "file": weights.relative_to(root).as_posix(),
        "bytes": 4, "sha256": sha256(b"mock").hexdigest(),
    }), encoding="utf-8")
    assert default_model(root) == weights
    weights.write_bytes(b"edit")
    with pytest.raises(ValueError, match="SHA-256"):
        default_model(root)


def test_preview_model_draws_objects_without_claiming_missing_ppe(monkeypatch):
    mock = SimpleNamespace(detect=lambda _: [Detection("helmet", Box(4, 4, 25, 25), .92)])
    monkeypatch.setattr("safegate.vision.media_web.UltralyticsDetector", lambda *a, **kw: mock)
    model = FrameDetector("fake", preview_only=True)
    with TestClient(create_media_app(ASSETS, model, preview_only=True), base_url=BASE) as client:
        assert client.get("/api/status").json() == {"ready": True, "mode": "preview"}
        response = client.post("/api/detect", content=jpeg(), headers={"Content-Type": "image/jpeg"})
        assert response.is_success
        assert response.json()["boxes"][0]["kind"] == "helmet"
        assert response.json()["people"] == []
