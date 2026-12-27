from pathlib import Path

import cv2
import numpy as np
import pytest

from safegate.alerts import LocalAlertManager
from safegate.core.gate import GateEvent
from safegate.core.geometry import Box
from safegate.core.rules import RuleDecision
from safegate.storage.evidence import EvidenceStore
from safegate.storage.sqlite import EventStore
from safegate.vision.detector import _belongs_to_person


def test_event_store_persists_event_and_alert(tmp_path) -> None:
    store = EventStore(tmp_path / "events.db")
    event_id = store.save_event(GateEvent(
        track_id=2, direction="entering",
        decision=RuleDecision(("hardhat",), "warning", True),
    ))
    store.save_alert(event_id, "local")
    row = store.connection.execute("SELECT track_id, severity FROM events").fetchone()
    alert = store.connection.execute("SELECT channel, status FROM alerts").fetchone()
    store.close()
    assert row == (2, "warning")
    assert alert == ("local", "sent")


def test_ppe_association_does_not_cross_people() -> None:
    first = Box(0, 0, 100, 200)
    second = Box(200, 0, 300, 200)
    assert _belongs_to_person(Box(30, 10, 70, 40), first)
    assert not _belongs_to_person(Box(230, 10, 270, 40), first)
    assert _belongs_to_person(Box(230, 10, 270, 40), second)


def test_evidence_retention_and_checksum(tmp_path) -> None:
    evidence = EvidenceStore(tmp_path / "evidence", retention_days=1)
    path = evidence.root / "old.txt"
    path.write_text("safe", encoding="utf-8")
    assert len(evidence.checksum(path)) == 64
    path.touch()
    assert evidence.purge_expired(now=path.stat().st_mtime + 86401) == 1


def test_evidence_writes_a_decodable_image(tmp_path: Path) -> None:
    evidence = EvidenceStore(tmp_path / "evidence")
    frame = np.zeros((32, 48, 3), dtype=np.uint8)

    saved = evidence.save_frame(frame, event_id=7)

    assert saved.parent == evidence.root
    assert saved.name.startswith("event_7_")
    image = cv2.imread(str(saved))
    assert image is not None
    assert image.shape == frame.shape


def test_evidence_reports_failed_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    evidence = EvidenceStore(tmp_path / "evidence")
    monkeypatch.setattr(cv2, "imwrite", lambda path, frame: False)

    with pytest.raises(RuntimeError, match="Cannot write evidence"):
        evidence.save_frame(np.zeros((32, 48, 3), dtype=np.uint8), event_id=7)


def test_local_alert_cooldown() -> None:
    manager = LocalAlertManager(cooldown_seconds=60, sound=False)
    event = GateEvent(1, "entering", RuleDecision(("hardhat",), "warning", True))
    assert manager.notify(event)
    assert not manager.notify(event)


def test_local_alert_ignores_compliant_event_without_consuming_cooldown() -> None:
    manager = LocalAlertManager(cooldown_seconds=60, sound=False)
    compliant = GateEvent(1, "entering", RuleDecision((), "ok", False))
    violation = GateEvent(1, "entering", RuleDecision(("hardhat",), "warning", True))
    assert not manager.notify(compliant)
    assert manager.notify(violation)


def test_retention_does_not_follow_symlink_outside_root(tmp_path) -> None:
    evidence = EvidenceStore(tmp_path / "evidence", retention_days=1)
    outside = tmp_path / "outside.txt"
    outside.write_text("keep", encoding="utf-8")
    link = evidence.root / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        return
    assert evidence.purge_expired(now=outside.stat().st_mtime + 86401) == 0
    assert outside.exists()


def test_event_store_supports_concurrent_writes(tmp_path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    store = EventStore(tmp_path / "threaded.db")
    event = GateEvent(1, "entering", RuleDecision(("hardhat",), "warning", True))
    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(store.save_event, [event] * 20))
    assert len(ids) == 20
    assert len(store.list_events(100)) == 20
    store.close()
