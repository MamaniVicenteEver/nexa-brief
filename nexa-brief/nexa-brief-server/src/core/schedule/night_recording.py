"""Time limits and readiness for server-owned overnight video recordings."""
from __future__ import annotations

import asyncio
from contextvars import ContextVar
from datetime import datetime, time, timedelta, timezone
from time import monotonic
from zoneinfo import ZoneInfo

import httpx

START = time(23)
END = time(5)
deadline: ContextVar[datetime | None] = ContextVar("night_recording_deadline", default=None)
WINDOW_CLOSED = "Terminó la franja de grabación nocturna."
VPS_UNAVAILABLE = "El VPS no está disponible para iniciar la grabación."
_health = (0.0, False)


def window_end(now: datetime, zone: str) -> datetime | None:
    local = now.astimezone(ZoneInfo(zone))
    wall = local.time()
    if END <= wall < START:
        return None
    date = local.date() + timedelta(days=wall >= START)
    return datetime.combine(date, END, local.tzinfo).astimezone(timezone.utc)


def next_window(now: datetime, zone: str) -> datetime:
    local = now.astimezone(ZoneInfo(zone))
    date = local.date() + timedelta(days=local.time() >= START)
    return datetime.combine(date, START, local.tzinfo).astimezone(timezone.utc)


async def vps_ready() -> bool:
    from src.adapters.private_media.client import PrivateMediaClient

    global _health
    if monotonic() < _health[0]:
        return _health[1]
    try:
        async with PrivateMediaClient()._http() as client:
            response = await client.get("/healthz", timeout=5)
        ready = response.status_code == 200 and response.json().get("queue") == "ok"
    except (httpx.HTTPError, ValueError):
        ready = False
    _health = monotonic() + 15, ready
    return ready


async def within_window(factory):
    until = deadline.get()
    if until is None:
        return await factory()
    seconds = (until - datetime.now(timezone.utc)).total_seconds()
    if seconds <= 0:
        raise RuntimeError(WINDOW_CLOSED)
    try:
        return await asyncio.wait_for(factory(), timeout=seconds)
    except asyncio.TimeoutError as exc:
        raise RuntimeError(WINDOW_CLOSED) from exc
