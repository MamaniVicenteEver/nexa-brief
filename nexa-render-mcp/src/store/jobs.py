"""MCP-owned state: opaque aliases and jobs. Agent text is never stored here."""
from __future__ import annotations

import asyncio
import fcntl
import hashlib
import os
import secrets
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

_TERMINAL = {"completed", "failed", "needs_review"}
# Existing SQLite rows use these Spanish kind strings. Keep writing them so upgrades
# can read the current database without a destructive migration.
_STORED_ALIAS_KIND = {
    "category": "categoria",
    "design": "diseno",
    "character": "personaje",
}


def _stored_kind(kind: str) -> str:
    return _STORED_ALIAS_KIND.get(kind, kind)


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._admission_dir = path.parent / ".admission-locks"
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
                CREATE TABLE IF NOT EXISTS pending_creations(
                    owner TEXT NOT NULL, request_hash TEXT NOT NULL, request_key TEXT NOT NULL UNIQUE,
                    created_at REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(owner, request_hash));
                CREATE TABLE IF NOT EXISTS image_jobs(
                    job_id TEXT PRIMARY KEY, internal_id TEXT NOT NULL, owner TEXT NOT NULL,
                    created_at REAL NOT NULL, last_state TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS image_pending_creations(
                    owner TEXT NOT NULL, request_hash TEXT NOT NULL, request_key TEXT NOT NULL UNIQUE,
                    created_at REAL NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(owner, request_hash));
                """
            )
            # Existing pending rows have an uncertain history: never treat them
            # as a first attempt after upgrading the store.
            self._db.execute("BEGIN IMMEDIATE")
            try:
                columns = {row[1] for row in self._db.execute("PRAGMA table_info(pending_creations)")}
                if "attempts" not in columns:
                    self._db.execute("ALTER TABLE pending_creations ADD COLUMN attempts INTEGER NOT NULL DEFAULT 1")
                self._db.commit()
            except BaseException:
                self._db.rollback()
                raise

    # Opaque aliases -------------------------------------------------------
    def alias_for(self, kind: str, real: str, prefix: str) -> str:
        storage_kind = _stored_kind(kind)
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT alias FROM aliases WHERE kind=? AND real=?", (storage_kind, real)
                ).fetchone()
                if row:
                    self._db.commit()
                    return row[0]

                for _attempt in range(32):
                    alias = f"{prefix}_{secrets.token_hex(3)}"
                    try:
                        self._db.execute(
                            "INSERT INTO aliases(kind, alias, real) VALUES(?,?,?)",
                            (storage_kind, alias, real),
                        )
                    except sqlite3.IntegrityError:
                        # Another writer may have inserted this real alias, or
                        # this random alias may already belong to another row.
                        row = self._db.execute(
                            "SELECT alias FROM aliases WHERE kind=? AND real=?", (storage_kind, real)
                        ).fetchone()
                        if row:
                            self._db.commit()
                            return row[0]
                        collision = self._db.execute(
                            "SELECT 1 FROM aliases WHERE alias=?", (alias,)
                        ).fetchone()
                        if collision:
                            continue
                        raise

                    self._db.commit()
                    return alias

                raise RuntimeError("Unable to allocate a unique alias after repeated collisions")
            except BaseException:
                self._db.rollback()
                raise

    def real_for(self, kind: str, alias: str) -> str | None:
        storage_kind = _stored_kind(kind)
        with self._lock:
            row = self._db.execute("SELECT real FROM aliases WHERE kind=? AND alias=?", (storage_kind, alias)).fetchone()
        return row[0] if row else None

    # Jobs ------------------------------------------------------------------
    def pending_creation(self, owner: str, request_hash: str) -> str | None:
        with self._lock:
            row = self._db.execute(
                "SELECT request_key FROM pending_creations WHERE owner=? AND request_hash=?", (owner, request_hash)
            ).fetchone()
        return row[0] if row else None

    def begin_creation(self, owner: str, request_hash: str) -> str:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT request_key FROM pending_creations WHERE owner=? AND request_hash=?", (owner, request_hash)
                ).fetchone()
                key = row[0] if row else secrets.token_hex(24)
                if row is None:
                    self._db.execute(
                        "INSERT INTO pending_creations(owner,request_hash,request_key,created_at,attempts) VALUES(?,?,?,?,0)",
                        (owner, request_hash, key, time.time()),
                    )
                self._db.commit()
                return key
            except BaseException:
                self._db.rollback()
                raise

    def pending_count(self, owner: str, since: float = 0) -> int:
        with self._lock:
            return self._db.execute(
                "SELECT COUNT(*) FROM pending_creations WHERE owner=? AND created_at>=?", (owner, since)
            ).fetchone()[0]

    def mark_creation_attempt(self, owner: str, request_hash: str, request_key: str) -> int:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                result = self._db.execute(
                    "UPDATE pending_creations SET attempts=attempts+1 WHERE owner=? AND request_hash=? AND request_key=?",
                    (owner, request_hash, request_key),
                )
                if result.rowcount != 1:
                    raise ValueError("Pending creation not found")
                count = self._db.execute(
                    "SELECT attempts FROM pending_creations WHERE owner=? AND request_hash=?", (owner, request_hash)
                ).fetchone()[0]
                self._db.commit()
                return count
            except BaseException:
                self._db.rollback()
                raise

    def cancel_creation(self, owner: str, request_hash: str, request_key: str) -> None:
        with self._lock:
            self._db.execute(
                "DELETE FROM pending_creations WHERE owner=? AND request_hash=? AND request_key=?",
                (owner, request_hash, request_key),
            )
            self._db.commit()

    def finish_creation(self, owner: str, request_hash: str, production_id: str, state: str) -> str:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT created_at FROM pending_creations WHERE owner=? AND request_hash=?", (owner, request_hash)
                ).fetchone()
                if row is None:
                    raise ValueError("Pending creation not found")
                job_id = f"job_{secrets.token_hex(5)}"
                self._db.execute(
                    "INSERT INTO jobs(job_id, production_id, owner, created_at, last_state) VALUES(?,?,?,?,?)",
                    (job_id, production_id, owner, row[0], state),
                )
                self._db.execute("DELETE FROM pending_creations WHERE owner=? AND request_hash=?", (owner, request_hash))
                self._db.commit()
                return job_id
            except BaseException:
                self._db.rollback()
                raise

    @asynccontextmanager
    async def admission(self, owner: str):
        """Serialize quota checks and job creation per owner across local workers."""
        self._admission_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        name = hashlib.sha256(owner.encode("utf-8")).hexdigest() + ".lock"
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self._admission_dir / name, flags, 0o600)
        acquired = False
        try:
            deadline = time.monotonic() + 30
            while not acquired:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Job admission lock timed out") from None
                    await asyncio.sleep(0.05)
            yield
        finally:
            if acquired:
                fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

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

    def owned_jobs_page(self, owner: str, offset: int, limit: int) -> list[dict]:
        """Page only the caller's opaque video jobs, newest first."""
        with self._lock:
            rows = self._db.execute(
                "SELECT job_id, production_id FROM jobs WHERE owner=? ORDER BY created_at DESC, job_id DESC LIMIT ? OFFSET ?",
                (owner, limit, offset),
            ).fetchall()
        return [{"job_id": row[0], "production_id": row[1]} for row in rows]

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

    def image_job(self, job_id: str, owner: str) -> dict | None:
        with self._lock:
            row = self._db.execute(
                "SELECT internal_id, last_state FROM image_jobs WHERE job_id=? AND owner=?",
                (job_id, owner),
            ).fetchone()
        return {"internal_id": row[0], "last_state": row[1]} if row else None

    def set_image_state(self, job_id: str, state: str) -> None:
        with self._lock:
            self._db.execute("UPDATE image_jobs SET last_state=? WHERE job_id=?", (state, job_id))
            self._db.commit()

    def active_image_jobs(self, owner: str) -> list[tuple[str, str]]:
        with self._lock:
            return self._db.execute(
                "SELECT job_id, internal_id FROM image_jobs WHERE owner=? AND last_state IN "
                "('needs_input', 'ready_to_render', 'draft', 'rendering')", (owner,),
            ).fetchall()

    def image_pending_creation(self, owner: str, request_hash: str) -> str | None:
        with self._lock:
            row = self._db.execute(
                "SELECT request_key FROM image_pending_creations WHERE owner=? AND request_hash=?",
                (owner, request_hash),
            ).fetchone()
        return row[0] if row else None

    def images_created_since(self, owner: str, since: float) -> int:
        with self._lock:
            return self._db.execute(
                "SELECT COUNT(*) FROM image_jobs WHERE owner=? AND created_at>=?", (owner, since),
            ).fetchone()[0]

    def begin_image_creation(self, owner: str, request_hash: str) -> tuple[str, int]:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT request_key, attempts FROM image_pending_creations WHERE owner=? AND request_hash=?",
                    (owner, request_hash),
                ).fetchone()
                if row is None:
                    key, attempts = secrets.token_hex(24), 1
                    self._db.execute("INSERT INTO image_pending_creations VALUES(?,?,?,?,?)",
                                     (owner, request_hash, key, time.time(), attempts))
                else:
                    key, attempts = row[0], row[1] + 1
                    self._db.execute("UPDATE image_pending_creations SET attempts=? WHERE owner=? AND request_hash=?",
                                     (attempts, owner, request_hash))
                self._db.commit()
                return key, attempts
            except BaseException:
                self._db.rollback()
                raise

    def image_pending_count(self, owner: str, since: float = 0) -> int:
        with self._lock:
            return self._db.execute(
                "SELECT COUNT(*) FROM image_pending_creations WHERE owner=? AND created_at>=?", (owner, since),
            ).fetchone()[0]

    def cancel_image_creation(self, owner: str, request_hash: str) -> None:
        with self._lock:
            self._db.execute("DELETE FROM image_pending_creations WHERE owner=? AND request_hash=?",
                             (owner, request_hash))
            self._db.commit()

    def finish_image_creation(self, owner: str, request_hash: str, internal_id: str, state: str) -> str:
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT created_at FROM image_pending_creations WHERE owner=? AND request_hash=?",
                    (owner, request_hash),
                ).fetchone()
                if row is None:
                    raise ValueError("Pending image creation not found")
                job_id = "ipost_" + secrets.token_hex(5)
                self._db.execute("INSERT INTO image_jobs VALUES(?,?,?,?,?)", (job_id, internal_id, owner, row[0], state))
                self._db.execute("DELETE FROM image_pending_creations WHERE owner=? AND request_hash=?",
                                 (owner, request_hash))
                self._db.commit()
                return job_id
            except BaseException:
                self._db.rollback()
                raise
