"""Short-lived upload slots for images the assistant generates or holds locally.

An agent cannot pass megabytes of image data as tool arguments. It asks for an
upload slot, sends the file with a plain HTTP PUT, and then submits the media
item with the slot ID. Slots belong to one owner and one job, accept one file,
and expire after a short time.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
import threading
import time
from pathlib import Path

_ID = re.compile(r"^up_[0-9a-f]{40}$")
_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


class UploadError(ValueError):
    """Safe message for the client."""


def sniff(data: bytes) -> str | None:
    for signature, kind in _SIGNATURES:
        if data.startswith(signature):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class Uploads:
    def __init__(self, root: Path, *, ttl: int = 1800, max_bytes: int = 10 * 1024 * 1024,
                 max_pending: int = 48):
        self.root = root
        self.ttl = ttl
        self.max_bytes = max_bytes
        self.max_pending = max_pending
        self._lock = threading.Lock()

    def _meta_path(self, upload_id: str) -> Path:
        if not _ID.fullmatch(upload_id):
            raise UploadError("unknown upload")
        return self.root / f"{upload_id}.json"

    def _write_meta(self, path: Path, meta: dict) -> None:
        fd, name = tempfile.mkstemp(prefix=".meta-", dir=self.root)
        with os.fdopen(fd, "w") as handle:
            json.dump(meta, handle)
        os.replace(name, path)

    def _purge(self, now: float) -> None:
        for meta_path in self.root.glob("up_*.json"):
            try:
                meta = json.loads(meta_path.read_text())
            except (OSError, ValueError):
                continue
            if meta.get("expires", 0) < now:
                meta_path.with_suffix(".bin").unlink(missing_ok=True)
                meta_path.unlink(missing_ok=True)

    def create(self, owner: str, job_id: str, count: int) -> list[dict]:
        now = time.time()
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            self._purge(now)
            pending = 0
            for meta_path in self.root.glob("up_*.json"):
                try:
                    pending += json.loads(meta_path.read_text()).get("owner") == owner
                except (OSError, ValueError):
                    continue
            if pending + count > self.max_pending:
                raise UploadError("too many open uploads; submit or wait for the earlier ones to expire")
            slots = []
            for _ in range(count):
                upload_id = "up_" + secrets.token_hex(20)
                self._write_meta(self._meta_path(upload_id), {
                    "owner": owner, "job_id": job_id, "expires": now + self.ttl, "size": None, "type": None})
                slots.append({"upload_id": upload_id, "expires_in_seconds": self.ttl})
            return slots

    def receive(self, upload_id: str, data: bytes) -> dict:
        now = time.time()
        with self._lock:
            path = self._meta_path(upload_id)
            try:
                meta = json.loads(path.read_text())
            except (OSError, ValueError):
                raise UploadError("unknown upload") from None
            if meta["expires"] < now:
                raise UploadError("upload expired")
            if meta.get("size") is not None:
                raise UploadError("this upload already has a file")
            if not data or len(data) > self.max_bytes:
                raise UploadError(f"send 1 byte to {self.max_bytes // (1024 * 1024)} MB")
            kind = sniff(data)
            if kind is None:
                raise UploadError("send a PNG, JPEG or WebP image")
            fd, name = tempfile.mkstemp(prefix=".data-", dir=self.root)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(name, path.with_suffix(".bin"))
            meta.update(size=len(data), type=kind)
            self._write_meta(path, meta)
            return {"upload_id": upload_id, "bytes": len(data), "type": kind}

    def take(self, owner: str, job_id: str, upload_id: str) -> bytes:
        with self._lock:
            path = self._meta_path(upload_id)
            try:
                meta = json.loads(path.read_text())
            except (OSError, ValueError):
                raise UploadError("unknown upload") from None
            if meta.get("owner") != owner or meta.get("job_id") != job_id:
                raise UploadError("unknown upload")
            if meta["expires"] < time.time():
                raise UploadError("upload expired")
            if meta.get("size") is None:
                raise UploadError("the file was not uploaded yet")
            return path.with_suffix(".bin").read_bytes()
