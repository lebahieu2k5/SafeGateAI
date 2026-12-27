"""Read existing history without creating or migrating a dashboard database."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


def read_history(path: Path, limit: int, severity: str | None = None) -> list[dict[str, Any]]:
    path = path.resolve()
    if not path.is_file():
        raise FileNotFoundError("Chưa có SQLite tại đường dẫn đã chọn; dashboard không tạo DB mới")
    query = "SELECT id,track_id,direction,severity,missing_ppe,occurred_at FROM events"
    params: list[Any] = []
    if severity:
        query += " WHERE severity=?"
        params.append(severity)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(max(1, min(limit, 1000)))
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as connection:
        rows = connection.execute(query, params).fetchall()
    return [{"id": row[0], "track_id": row[1], "direction": row[2], "severity": row[3],
             "missing_ppe": json.loads(row[4]), "occurred_at": row[5]} for row in rows]