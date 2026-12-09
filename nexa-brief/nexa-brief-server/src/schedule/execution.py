"""Bounded, local-only protocol between Schedule and the subscription executor."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import socket
import struct
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_FRAME = 1_000_000
MAX_IMAGE_BYTES = 330_000
RPC_TIMEOUT = 3.0
EFFORTS = {"codex": ("low", "medium", "high", "xhigh", "max"), "claude": ("low", "medium", "high")}
IMAGE_DESIGNS = ("cara-a-cara",)


class EditorialTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,80}$")
    actor: str = Field(pattern=r"^[A-Za-z0-9_.+@:-]{1,200}$")
    provider: Literal["claude", "codex"]
    model: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
    effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None
    prompt: str = Field(min_length=1, max_length=180_000)
    kind: Literal["text", "research", "image"] = "text"


class ExecutorUnavailable(RuntimeError):
    """The daemon could not confirm the operation. The same task ID can be retried."""


class ExecutorRejected(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def peer_uid(connection) -> int:
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    return struct.unpack("3i", credentials)[1]


def frame(value: dict) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode() + b"\n"


async def executor_call(path: Path, uid: int, operation: str, **fields) -> dict:
    async def request() -> dict:
        reader, writer = await asyncio.open_unix_connection(os.fspath(path), limit=MAX_FRAME)
        try:
            if peer_uid(writer.get_extra_info("socket")) != uid:
                raise ExecutorUnavailable("Editorial executor has an unexpected owner.")
            message = frame({"op": operation, **fields})
            if len(message) > MAX_FRAME:
                raise ExecutorRejected("task_too_large")
            writer.write(message)
            await writer.drain()
            response = json.loads(await reader.readline())
            if not isinstance(response, dict) or not response.get("ok"):
                raise ExecutorRejected(response.get("error", "invalid_reply") if isinstance(response, dict) else "invalid_reply")
            return response["data"]
        finally:
            writer.close()

    try:
        return await asyncio.wait_for(request(), timeout=RPC_TIMEOUT)
    except ExecutorRejected:
        raise
    except (OSError, TimeoutError, asyncio.TimeoutError, ValueError, KeyError, ConnectionError) as exc:
        raise ExecutorUnavailable("The editorial executor did not confirm the operation.") from exc
