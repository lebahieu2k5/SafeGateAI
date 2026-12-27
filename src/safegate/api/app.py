"""Small FastAPI facade around the SQLite event store."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from safegate.storage.sqlite import EventStore


def create_app(database: str | Path | None = None) -> Any:
    try:
        from fastapi import FastAPI, HTTPException, Query
    except ImportError as exc:
        raise RuntimeError(
            "FastAPI chưa được cài. Chạy: python -m pip install -e \".[api]\""
        ) from exc
    db_path = database or os.getenv("SAFEGATE_DB") or "data/safegate.db"

    @asynccontextmanager
    async def lifespan(application: Any) -> Any:
        store = EventStore(db_path)
        try:
            application.state.store = store
            yield
        finally:
            store.close()

    app = FastAPI(title="SafeGate AI API", version="0.1.0", lifespan=lifespan)

    @app.get("/health/live")
    def liveness() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def readiness() -> dict[str, str]:
        if not app.state.store.health():
            raise HTTPException(status_code=503, detail="database unavailable")
        return {"status": "ready"}

    @app.get("/events")
    def events(limit: int = Query(default=100, ge=1, le=1000),
               severity: str | None = None) -> list[dict[str, object]]:
        store: EventStore = app.state.store
        return store.list_events(limit, severity)

    return app


try:
    app = create_app()
except RuntimeError:
    # Keep importing the package safe when the optional API extra is absent.
    # The server entrypoint still raises a clear installation error when used.
    app = None
