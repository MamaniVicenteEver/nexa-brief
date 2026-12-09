"""Persistent FIFO queue for the host's subscription sessions."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3

from .execution import EditorialTask, ExecutorRejected

MAX_ACTIVE = 100
MAX_PER_ACTOR = 12
MAX_ATTEMPTS = 2


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ExecutorQueue:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                seq INTEGER PRIMARY KEY,
                id TEXT NOT NULL UNIQUE,
                fingerprint TEXT NOT NULL,
                profile TEXT NOT NULL,
                actor TEXT NOT NULL,
                payload TEXT NOT NULL,
                state TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                result TEXT,
                error TEXT
            );
            CREATE INDEX IF NOT EXISTS tasks_queue ON tasks(state, seq);
            CREATE INDEX IF NOT EXISTS tasks_actor ON tasks(profile, actor, state);
        """)

    def close(self):
        self.db.close()

    def counts(self) -> dict[str, int]:
        return {row[0]: row[1] for row in self.db.execute("SELECT state, COUNT(*) FROM tasks GROUP BY state")}

    def get(self, task_id: str) -> dict | None:
        row = self.db.execute("""
            SELECT id AS task_id, state, attempts, created_at, updated_at, result, error
            FROM tasks WHERE id = ?
        """, (task_id,)).fetchone()
        return dict(row) if row else None

    def enqueue(self, task: EditorialTask) -> dict:
        # Preserve the fingerprint of text tasks admitted by the original protocol.
        payload = task.model_dump_json(exclude={"kind"} if task.kind == "text" else None)
        fingerprint = sha256(payload.encode()).hexdigest()
        now = _now()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            existing = self.db.execute("SELECT fingerprint FROM tasks WHERE id = ?", (task.task_id,)).fetchone()
            if existing:
                if existing[0] != fingerprint:
                    raise ExecutorRejected("task_id_conflict")
            else:
                active = "FROM tasks WHERE state IN ('queued', 'running')"
                if self.db.execute(f"SELECT COUNT(*) {active}").fetchone()[0] >= MAX_ACTIVE:
                    raise ExecutorRejected("queue_full")
                actor_pending = self.db.execute(f"SELECT COUNT(*) {active} AND profile = ? AND actor = ?",
                                                (task.profile, task.actor)).fetchone()[0]
                if actor_pending >= MAX_PER_ACTOR:
                    raise ExecutorRejected("actor_queue_full")
                self.db.execute("""
                    INSERT INTO tasks(id, fingerprint, profile, actor, payload, state, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'queued', ?, ?)
                """, (task.task_id, fingerprint, task.profile, task.actor, payload, now, now))
        return self.get(task.task_id)

    def claim(self) -> tuple[EditorialTask, int] | None:
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT id, payload, attempts FROM tasks WHERE state = 'queued' ORDER BY seq LIMIT 1").fetchone()
            if not row:
                return None
            self.db.execute("UPDATE tasks SET state = 'running', attempts = attempts + 1, updated_at = ? WHERE id = ?",
                            (_now(), row["id"]))
            return EditorialTask.model_validate_json(row["payload"]), row["attempts"] + 1

    def recover(self):
        with self.db:
            self.db.execute("""
                UPDATE tasks SET state = CASE WHEN attempts < ? THEN 'queued' ELSE 'failed' END,
                    error = CASE WHEN attempts < ? THEN NULL ELSE 'worker_interrupted' END, updated_at = ?
                WHERE state = 'running'
            """, (MAX_ATTEMPTS, MAX_ATTEMPTS, _now()))

    def finish(self, task_id: str, *, result: str | None = None, error: str | None = None):
        with self.db:
            self.db.execute("""
                UPDATE tasks SET state = ?, result = ?, error = ?, updated_at = ?
                WHERE id = ? AND state = 'running'
            """, ("failed" if error else "succeeded", result, error, _now(), task_id))

    def cancel(self, task_id: str) -> dict | None:
        with self.db:
            self.db.execute("""
                UPDATE tasks SET state = 'cancelled', updated_at = ?
                WHERE id = ? AND state IN ('queued', 'running')
            """, (_now(), task_id))
        return self.get(task_id)
