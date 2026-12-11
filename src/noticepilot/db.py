from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


SCHEMA = """
CREATE TABLE IF NOT EXISTS processed_emails (
    message_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    notice_json TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notice_rows (
    message_id TEXT PRIMARY KEY,
    source_key TEXT,
    fingerprint TEXT NOT NULL,
    sheet_row INTEGER,
    calendar_event_id TEXT,
    title TEXT,
    deadline TEXT,
    status TEXT,
    reason TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pending_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT NOT NULL,
    notice_json TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS failed_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    payload TEXT NOT NULL,
    error TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT,
    updated_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(SCHEMA)
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(notice_rows)").fetchall()}
            if "source_key" not in columns:
                connection.execute("ALTER TABLE notice_rows ADD COLUMN source_key TEXT")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._connect() as connection:
            yield connection
            connection.commit()

    def is_processed(self, message_id: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM processed_emails WHERE message_id = ?", (message_id,)
            ).fetchone()
        return row is not None

    def mark_processed(self, message_id: str, status: str, notice_json: dict | None = None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(notice_json, default=str) if notice_json else None
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO processed_emails(message_id,status,notice_json,updated_at) VALUES(?,?,?,?) "
                "ON CONFLICT(message_id) DO UPDATE SET status=excluded.status, notice_json=excluded.notice_json, updated_at=excluded.updated_at",
                (message_id, status, payload, now),
            )

    def upsert_notice(self, message_id: str, fingerprint: str, title: str, deadline: str | None,
                      status: str, reason: str, sheet_row: int | None = None,
                      calendar_event_id: str | None = None, source_key: str | None = None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.transaction() as connection:
            existing = connection.execute(
                "SELECT message_id, sheet_row, calendar_event_id FROM notice_rows WHERE message_id = ?", (message_id,) 
            ).fetchone()
            if not existing and source_key:
                existing = connection.execute(
                    "SELECT message_id, sheet_row, calendar_event_id FROM notice_rows WHERE source_key = ?", (source_key,) 
                ).fetchone()
            if existing:
                canonical_id = existing["message_id"]
                sheet_row = sheet_row if sheet_row is not None else existing["sheet_row"]
                calendar_event_id = calendar_event_id if calendar_event_id is not None else existing["calendar_event_id"]
            else:
                canonical_id = message_id
            connection.execute(
                "INSERT INTO notice_rows(message_id,source_key,fingerprint,sheet_row,calendar_event_id,title,deadline,status,reason,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(message_id) DO UPDATE SET "
                "source_key=excluded.source_key,fingerprint=excluded.fingerprint,sheet_row=excluded.sheet_row,calendar_event_id=excluded.calendar_event_id," 
                "title=excluded.title,deadline=excluded.deadline,status=excluded.status,reason=excluded.reason,updated_at=excluded.updated_at",
                (canonical_id, source_key, fingerprint, sheet_row, calendar_event_id, title, deadline, status, reason, now),
            )

    def get_notice(self, message_id: str) -> sqlite3.Row | None:
        with self._connect() as connection:
            return connection.execute("SELECT * FROM notice_rows WHERE message_id = ?", (message_id,)).fetchone()

    def get_notice_by_source(self, source_key: str) -> sqlite3.Row | None:
        with self._connect() as connection:
            return connection.execute("SELECT * FROM notice_rows WHERE source_key = ?", (source_key,)).fetchone()

    def save_pending(self, message_id: str, notice_json: dict, reason: str) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO pending_actions(message_id,notice_json,reason,status,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (message_id, json.dumps(notice_json, default=str), reason, "pending", now, now),
            )
            return int(cursor.lastrowid)

    def list_pending(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute(
                "SELECT * FROM pending_actions WHERE status = 'pending' ORDER BY id"
            ).fetchall()

    def update_pending(self, action_id: int, status: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.transaction() as connection:
            connection.execute(
                "UPDATE pending_actions SET status=?, updated_at=? WHERE id=?", (status, now, action_id)
            )

    def enqueue_failed(self, message_id: str, operation: str, payload: dict, error: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO failed_queue(message_id,operation,payload,error,attempts,next_attempt_at,updated_at) "
                "VALUES(?,?,?,?,0,?,?)",
                (message_id, operation, json.dumps(payload, default=str), error, now, now),
            )

    def list_failed(self) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute("SELECT * FROM failed_queue ORDER BY id").fetchall()

    def list_upcoming_deadlines(self, now: datetime, horizon: datetime) -> list[sqlite3.Row]:
        now_text = now.isoformat()
        horizon_text = horizon.isoformat()
        with self._connect() as connection:
            return connection.execute(
                "SELECT title, deadline, status FROM notice_rows WHERE deadline IS NOT NULL AND deadline >= ? AND deadline <= ? ORDER BY deadline",
                (now_text, horizon_text),
            ).fetchall()

    def increment_failed_attempt(self, failed_id: int, error: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.transaction() as connection:
            connection.execute(
                "UPDATE failed_queue SET attempts=attempts+1,error=?,next_attempt_at=?,updated_at=? WHERE id=?",
                (error, now, now, failed_id),
            )

    def remove_failed(self, failed_id: int) -> None:
        with self.transaction() as connection:
            connection.execute("DELETE FROM failed_queue WHERE failed_id" if False else "DELETE FROM failed_queue WHERE id=?", (failed_id,))
