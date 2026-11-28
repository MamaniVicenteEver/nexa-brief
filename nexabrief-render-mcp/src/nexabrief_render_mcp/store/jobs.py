"""Estado propio del MCP: alias opacos y jobs. Nunca guarda texto del agente."""
from __future__ import annotations

import secrets
import sqlite3
import threading
import time
from pathlib import Path

_TERMINAL = {"completed", "failed", "needs_review"}


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS aliases(
                    kind TEXT NOT NULL, alias TEXT PRIMARY KEY, real TEXT NOT NULL,
                    UNIQUE(kind, real));
                CREATE TABLE IF NOT EXISTS jobs(
                    job_id TEXT PRIMARY KEY, production_id TEXT NOT NULL, owner TEXT NOT NULL,
                    created_at REAL NOT NULL, last_state TEXT NOT NULL DEFAULT 'queued');
                """
            )

    # alias opacos ---------------------------------------------------------
    def alias_for(self, kind: str, real: str, prefix: str) -> str:
        with self._lock:
            row = self._db.execute("SELECT alias FROM aliases WHERE kind=? AND real=?", (kind, real)).fetchone()
            if row:
                return row[0]
            alias = f"{prefix}_{secrets.token_hex(3)}"
            self._db.execute("INSERT INTO aliases(kind, alias, real) VALUES(?,?,?)", (kind, alias, real))
            self._db.commit()
            return alias

    def real_for(self, kind: str, alias: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT real FROM aliases WHERE kind=? AND alias=?", (kind, alias)).fetchone()
        return row[0] if row else None

    # jobs ------------------------------------------------------------------
    def new_job(self, owner: str, production_id: str) -> str:
        job_id = f"job_{secrets.token_hex(5)}"
        with self._lock:
            self._db.execute(
                "INSERT INTO jobs(job_id, production_id, owner, created_at) VALUES(?,?,?,?)",
                (job_id, production_id, owner, time.time()),
            )
            self._db.commit()
        return job_id

    def job(self, job_id: str, owner: str) -> dict | None:
        with self._lock:
            row = self._db.execute(
                "SELECT production_id, last_state FROM jobs WHERE job_id=? AND owner=?", (job_id, owner)
            ).fetchone()
        return {"production_id": row[0], "last_state": row[1]} if row else None

    def set_state(self, job_id: str, state: str) -> None:
        with self._lock:
            self._db.execute("UPDATE jobs SET last_state=? WHERE job_id=?", (state, job_id))
            self._db.commit()

    def created_since(self, owner: str, since: float) -> int:
        with self._lock:
            return self._db.execute(
                "SELECT COUNT(*) FROM jobs WHERE owner=? AND created_at>=?", (owner, since)
            ).fetchone()[0]

    def active_jobs(self, owner: str) -> list[tuple[str, str]]:
        marks = ",".join("?" for _ in _TERMINAL)
        with self._lock:
            return self._db.execute(
                f"SELECT job_id, production_id FROM jobs WHERE owner=? AND last_state NOT IN ({marks})",
                (owner, *_TERMINAL),
            ).fetchall()
