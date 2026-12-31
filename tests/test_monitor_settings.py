import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from safegate.core.geometry import Box
from safegate.core.ppe import Detection
from safegate.vision.detector import PersonDetection
from safegate.vision.media_web import FrameDetector, create_media_app
from safegate.vision.settings import MonitorSettings, save_settings, settings_revision


@pytest.mark.parametrize("data", [{"roi": [0, 0, 0, 1]}, {"roi": [0, 0, 2, 1]},
                                  {"limb_confidence": float("nan")}, {"monitored": ["shoes"]},
                                  {"monitored": ["gloves", "gloves"]}, {"unknown": 1}])
def test_invalid_monitor_settings_rejected(data):
    with pytest.raises(ValueError):
        MonitorSettings.parse(data)


def test_defaults_round_trip():
    assert MonitorSettings.parse(MonitorSettings().data()) == MonitorSettings()


def test_page_reload_applies_saved_config_to_the_same_running_detector(tmp_path):
    path = tmp_path / "monitoring.yaml"
    path.write_text("{}", encoding="utf-8")
    detector = FrameDetector.__new__(FrameDetector)
    detector.combined = SimpleNamespace(
        limb_ppe=SimpleNamespace(confidence=.35, predictions=lambda _, people: ([], people)),
        predictions=lambda *args, **kwargs: (
            [Detection("hardhat", Box(10, 10, 20, 20), .99),
             Detection("hardhat", Box(70, 10, 80, 20), .99),
             Detection("gloves", Box(70, 40, 80, 50), .99)],
            [PersonDetection(Box(10, 10, 30, 80), .99, ()),
             PersonDetection(Box(60, 10, 90, 80), .99, ())],
        ),
    )
    updated = MonitorSettings.parse({"roi": [.5, 0, 1, 1], "monitored": ["hardhat"],
                                     "positive_confidence": .40, "negative_confidence": .60,
                                     "limb_confidence": .55})
    _, image = cv2.imencode(".jpg", np.zeros((100, 100, 3), dtype=np.uint8))
    stream = uuid4()
    with TestClient(create_media_app(Path("web/media"), detector, config_path=path),
                    base_url="http://localhost") as client:
        response = client.get("/api/monitoring")
        assert response.json()["monitoring"]["roi"] == [0, 0, 1, 1]
        assert response.headers["cache-control"] == "no-store"
        save_settings(path, updated, expected_revision=settings_revision(path))
        assert detector.settings == MonitorSettings()
        reloaded = client.get("/api/monitoring").json()
        assert reloaded["monitoring"] == updated.data()
        assert reloaded["restart_required_for_changes"] is False
        response = client.post(f"/api/detect?camera=true&stream_id={stream}&timestamp=1",
                               content=image.tobytes(), headers={"Content-Type": "image/jpeg"})
        assert response.is_success
        assert [box["kind"] for box in response.json()["boxes"]] == ["helmet"]
        people = response.json()["people"]
        assert len(people) == 1
        assert detector.combined.positive_confidence == .40
        assert detector.combined.negative_confidence == .60
        assert detector.combined.limb_ppe.confidence == .55


def test_reload_retains_last_valid_settings_if_file_is_invalid_or_missing(tmp_path):
    path = tmp_path / "monitoring.yaml"
    changed = MonitorSettings.parse({"roi": [.25, 0, 1, 1]})
    path.write_text(json.dumps(changed.data()), encoding="utf-8")
    with TestClient(create_media_app(Path("web/media"), config_path=path), base_url="http://localhost") as client:
        assert client.get("/api/monitoring").json()["monitoring"] == changed.data()
        path.write_text("roi: [", encoding="utf-8")
        invalid = client.get("/api/monitoring").json()
        assert invalid["monitoring"] == changed.data()
        assert invalid["reload_warning"]
        path.unlink()
        unavailable = client.get("/api/monitoring").json()
        assert unavailable["monitoring"] == changed.data()
        assert unavailable["reload_warning"]
        path.write_text("{}", encoding="utf-8")
        recovered = client.get("/api/monitoring").json()
        assert recovered["monitoring"] == MonitorSettings().data()
        assert not recovered.get("reload_warning")


def test_reload_keeps_settings_fixed_during_an_export(tmp_path, monkeypatch):
    path = tmp_path / "monitoring.yaml"
    path.write_text("{}", encoding="utf-8")
    detector = FrameDetector.__new__(FrameDetector)
    detector.combined = None
    export_started, export_finish = Event(), Event()

    def export_media(source, output, *args, **kwargs):
        export_started.set()
        if not export_finish.wait(10):
            raise ValueError("Timed out waiting to finish export")
        output.write_bytes(b"test output")

    monkeypatch.setattr("safegate.vision.media_web.export_media", export_media)
    app = create_media_app(Path("web/media"), detector, config_path=path)
    with TestClient(app, base_url="http://localhost") as client, ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(client.post, "/api/export?extension=jpg", content=b"test input")
        try:
            assert export_started.wait(5)
            path.write_text('{"roi": [0.5, 0, 1, 1]}', encoding="utf-8")
            during_export = client.get("/api/monitoring").json()
            assert during_export["monitoring"]["roi"] == [0, 0, 1, 1]
            assert during_export["reload_warning"]
        finally:
            export_finish.set()
        assert pending.result(5).is_success
        assert client.get("/api/monitoring").json()["monitoring"]["roi"] == [.5, 0, 1, 1]


def test_roi_and_labels_filter_output_without_cropping_model_input():
    detector = FrameDetector.__new__(FrameDetector)
    detector.settings = MonitorSettings.parse({"roi": [0, 0, .5, 1], "monitored": ["hardhat"]})
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    def predictions(value, **kwargs):
        assert value is frame
        return [Detection("hardhat", Box(10, 10, 20, 20)), Detection("gloves", Box(10, 40, 20, 50))], [
            PersonDetection(Box(10, 10, 30, 80), .9, (Detection("head", Box(10, 10, 20, 20)),)),
            PersonDetection(Box(60, 10, 90, 80), .9, ()),
        ]
    detector.combined = SimpleNamespace(predictions=predictions)
    result = detector.inspect_frame(frame, .35, still=True)
    assert len(result.people) == 1
    assert set(result.people[0].states) == {"hardhat"}
    assert [item["kind"] for item in result.boxes] == ["helmet"]


def test_limb_threshold_is_applied_without_turning_weak_evidence_into_missing():
    from safegate.vision.limb_ppe import LimbPPE
    from safegate.vision.ppe_warnings import ppe_states
    limb = LimbPPE.__new__(LimbPPE)
    limb.confidence = .6
    region = Box(25, 100, 65, 140)
    limb.detector = SimpleNamespace(detect=lambda *a, **kw: [Detection("boots", region, .5)])
    person = PersonDetection(Box(20, 10, 180, 290), .9, (Detection("visible-boots", region),))
    boxes, people = limb.predictions(np.zeros((300, 200, 3)), [person])
    assert boxes == []
    assert ppe_states(people[0], pose=True)["boots"] == "unknown"


def test_dashboard_renders_settings_without_touching_live_database(monkeypatch):
    from pathlib import Path

    from safegate.storage import history

    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    monkeypatch.setattr(history, "read_history", lambda *a: [])
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard.py")).run(timeout=15)
    assert not app.exception
    assert len(app.slider) == 3
    assert len(app.multiselect) == 1
    assert len(app.number_input) == 4


def test_dashboard_keeps_config_available_when_history_is_broken(monkeypatch):
    from pathlib import Path

    from safegate.storage import history

    AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
    def broken(*args):
        raise FileNotFoundError("no database")
    monkeypatch.setattr(history, "read_history", broken)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard.py")).run(timeout=15)
    assert not app.exception
    assert len(app.slider) == 3
    assert app.info


def test_malformed_yaml_is_reported_as_configuration_error(tmp_path):
    from safegate.vision.settings import load_settings
    path = tmp_path / "monitor.yaml"
    path.write_text("roi: [", encoding="utf-8")
    with pytest.raises(ValueError, match="YAML"):
        load_settings(path)


def test_save_settings_rejects_stale_dashboard_without_overwriting(tmp_path):
    from safegate.vision.settings import load_settings, save_settings, settings_revision
    path = tmp_path / "monitor.yaml"
    path.write_text("{}", encoding="utf-8")
    revision = settings_revision(path)
    changed = MonitorSettings.parse({"limb_confidence": .6})
    save_settings(path, changed, expected_revision=revision)
    assert load_settings(path) == changed
    with pytest.raises(ValueError, match="thay đổi"):
        save_settings(path, MonitorSettings(), expected_revision=revision)
    assert load_settings(path) == changed


def test_dashboard_database_typo_does_not_create_database(tmp_path):
    from safegate.storage.history import read_history
    missing = tmp_path / "typo.db"
    with pytest.raises(FileNotFoundError):
        read_history(missing, 100)
    assert not missing.exists()


def test_readonly_dashboard_history_filters_and_closes(tmp_path):
    from safegate.core.gate import GateEvent
    from safegate.core.rules import RuleDecision
    from safegate.storage.history import read_history
    from safegate.storage.sqlite import EventStore
    path = tmp_path / "events.db"
    store = EventStore(path)
    store.save_event(GateEvent(1, "entering", RuleDecision(("gloves",), "warning", True)))
    store.close()
    assert read_history(path, 10, "warning")[0]["missing_ppe"] == ["gloves"]
    assert read_history(path, 10, "critical") == []
    path.rename(tmp_path / "closed.db")
