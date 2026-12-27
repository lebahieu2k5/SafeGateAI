from pathlib import Path

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from safegate.storage.sqlite import EventStore


def test_optional_api_import_does_not_crash_without_extra() -> None:
    import safegate.api.app as module
    assert hasattr(module, "create_app")


def test_event_store_list_and_health(tmp_path) -> None:
    store = EventStore(tmp_path / "api.db")
    assert store.health()
    assert store.list_events() == []
    store.close()


def test_api_health_and_event_query_responses(tmp_path: Path) -> None:
    from safegate.api.app import create_app

    with TestClient(create_app(tmp_path / "internal.db")) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert client.get("/events", params={"limit": 1, "severity": "critical"}).json() == []
        invalid = client.get("/events", params={"limit": 0})
        assert invalid.status_code == 422
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready"}


def test_api_readiness_reports_database_failure(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    from safegate.api.app import create_app

    monkeypatch.setattr(EventStore, "health", lambda self: False)
    with TestClient(create_app(tmp_path / "unready.db")) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "database unavailable"}


def test_api_closes_sqlite_on_shutdown_and_can_start_again(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    import sqlite3

    import pytest

    from safegate.api.app import create_app

    opened = []

    def connect(path):
        store = EventStore(path)
        opened.append(store)
        return store

    monkeypatch.setattr("safegate.api.app.EventStore", connect)
    app = create_app(tmp_path / "restart.db")
    for _ in range(2):
        with TestClient(app) as client:
            assert client.get("/health/ready").is_success
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            opened[-1].health()
    assert len(opened) == 2
