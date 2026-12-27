"""Minimal SQLite event store with no ORM dependency."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from safegate.core.gate import GateEvent


class EventStore:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                track_id INTEGER NOT NULL, direction TEXT NOT NULL,
                severity TEXT NOT NULL, missing_ppe TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )
        """)
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL,
                channel TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
                FOREIGN KEY(event_id) REFERENCES events(id)
            )
        """)
        self.connection.commit()

    def save_event(self, event: GateEvent) -> int:
        with self._lock:
            cursor = self.connection.execute(
                "INSERT INTO events(track_id,direction,severity,missing_ppe,occurred_at) VALUES(?,?,?,?,?)",
                (event.track_id, event.direction, event.decision.severity,
                 json.dumps(event.decision.missing), datetime.now(timezone.utc).isoformat()),
            )
            self.connection.commit()
        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return an event id")
        return int(cursor.lastrowid)

    def save_alert(self, event_id: int, channel: str, status: str = "sent") -> None:
        with self._lock:
            self.connection.execute(
                "INSERT INTO alerts(event_id,channel,status,created_at) VALUES(?,?,?,?)",
                (event_id, channel, status, datetime.now(timezone.utc).isoformat()),
            )
            self.connection.commit()

    def list_events(self, limit: int = 100, severity: str | None = None) -> list[dict[str, object]]:
        """Return newest events for the API/dashboard."""
        limit = max(1, min(limit, 1000))
        if severity:
            rows = self.connection.execute(
                "SELECT id, track_id, direction, severity, missing_ppe, occurred_at "
                "FROM events WHERE severity=? ORDER BY id DESC LIMIT ?",
                (severity, limit),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT id, track_id, direction, severity, missing_ppe, occurred_at "
                "FROM events ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            {"id": row[0], "track_id": row[1], "direction": row[2],
             "severity": row[3], "missing_ppe": json.loads(row[4]),
             "occurred_at": row[5]}
            for row in rows
        ]

    def health(self) -> bool:
        return self.connection.execute("SELECT 1").fetchone() == (1,)

    def close(self) -> None:
        self.connection.close()
