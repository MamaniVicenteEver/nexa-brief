"""Persistent recording attempts and capacity decisions shared by the dispatchers."""
from __future__ import annotations

import math
import re
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from typing import Iterable
from zoneinfo import ZoneInfo

from src.core.schedule.night_recording import END, START, next_window, window_end

RESERVATION_BUFFER = timedelta(minutes=5)
START_TOLERANCE = timedelta(seconds=90)
DEFAULT_RECOVERY_UNTIL = "06:00"
BACKOFF_MINUTES = (1, 2, 5, 10, 15)
MAX_ATTEMPTS = 5
PENDING = {"scheduled", "waiting_preparation"}
OPEN = PENDING | {"dispatching", "recording"}


@dataclass(frozen=True)
class Attempt:
    id: str
    deadline: datetime
    resume_only: bool = False


attempt: ContextVar[Attempt | None] = ContextVar("scheduled_vps_attempt", default=None)


@dataclass(frozen=True)
class Slot:
    deadline: datetime | None
    next_check: datetime | None = None
    reason: str | None = None


def timestamp(value: str | None) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        return stamp.astimezone(timezone.utc) if stamp.tzinfo else None
    except ValueError:
        return None


def recovery_time(value: str | None) -> time | None:
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]{2}:[0-9]{2}", value):
        raise ValueError("Indica el fin de recuperación como HH:MM.")
    cutoff = time.fromisoformat(value)
    if not END < cutoff < START:
        raise ValueError("El fin de recuperación debe estar entre las 05:00 y las 23:00.")
    return cutoff


def recovery_end(now: datetime, zone: str, until: str | None) -> datetime | None:
    cutoff = recovery_time(until)
    local = now.astimezone(ZoneInfo(zone))
    if cutoff is None or not END <= local.time() < cutoff:
        return None
    return datetime.combine(local.date(), cutoff, local.tzinfo).astimezone(timezone.utc)


def recovering(row: dict, now: datetime) -> bool:
    start = timestamp(row.get("record_at"))
    return bool(row.get("overnight") and (
        row.get("record_wait_code") or (start and now - start > START_TOLERANCE)
    ))


def order_key(row: dict, now: datetime) -> tuple:
    start = timestamp(row.get("record_at")) or timestamp(row.get("created_at")) or now
    return (
        recovering(row, now), start, row.get("recording_batch_id") or "",
        row.get("recording_order") or 0, row.get("workflow_id") or "",
    )


def estimate_seconds(duration: float | None) -> int:
    # Includes packaging, both transfers, and verification; use a conservative
    # baseline when this revision has no measurements yet.
    if duration is None or not math.isfinite(duration) or duration <= 0:
        return 30 * 60
    return max(120, math.ceil(duration * 8 + 120))


def select_slot(row: dict, reservations: Iterable[dict], now: datetime, required_seconds: int) -> Slot:
    zone = row.get("timezone") or "America/La_Paz"
    night_end = window_end(now, zone)
    extension = row.get("recovery_until", DEFAULT_RECOVERY_UNTIL)
    daytime_end = timestamp(row.get("record_window_end"))
    end = night_end or (daytime_end if daytime_end and daytime_end > now else None)
    is_recovery = recovering(row, now)
    if end is None and is_recovery:
        end = recovery_end(now, zone, extension)
    if end is None:
        return Slot(None, next_window(now, zone), "outside_window")

    if is_recovery:
        upcoming = []
        for other in reservations:
            if other["workflow_id"] == row["workflow_id"] or other.get("state") in {"cancelled", "done", "attention"}:
                continue
            if other.get("record_state") not in OPEN or other.get("reuse_recording_id"):
                continue
            reserved = timestamp(other.get("record_at"))
            if reserved is None:
                continue
            if reserved <= now and not recovering(other, now):
                return Slot(None, None, "reservation_due")
            if now < reserved <= end:
                upcoming.append(reserved)
        if upcoming:
            reservation = min(upcoming)
            if now + timedelta(seconds=required_seconds) > reservation - RESERVATION_BUFFER:
                return Slot(None, reservation, "reserved_capacity")
            end = min(end, reservation - RESERVATION_BUFFER)
    if now + timedelta(seconds=required_seconds) > end:
        next_check = night_end if night_end and recovery_end(night_end, zone, extension) else next_window(now, zone)
        return Slot(None, next_check, "insufficient_window")
    return Slot(end)


def retry_after(now: datetime, failures: int) -> datetime:
    return now + timedelta(minutes=BACKOFF_MINUTES[min(max(failures - 1, 0), len(BACKOFF_MINUTES) - 1)])
