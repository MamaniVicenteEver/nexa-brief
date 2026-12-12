"""Versioned recording clips and one queue series per account and output."""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import structlog

from src.adapters.data.job_output_paths import checked_profile_path, resolve_v3_job_output
from src.adapters.publishing.video_clips import inspect_video, make_clip
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core import job_tracker
from src.core.data import coordination, documents
from src.core.heavy_work import heavy_work_slot
from src.core.schedule import queue_repository
from src.core.schedule.series_calendar import calendar, cuts, local_time

logger = structlog.get_logger(__name__)
_tasks: dict[str, asyncio.Task] = {}
_id = re.compile(r"[a-f0-9]{40}")


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:40]


def get(series_id: str) -> dict:
    if not _id.fullmatch(series_id):
        raise LookupError("Serie no encontrada.")
    draft = documents("video_series").get(series_id)
    if not draft:
        raise LookupError("Serie no encontrada.")
    return draft


def _source(job_id: str, format: str) -> Path:
    job = job_tracker.get(job_id)
    if not job:
        raise LookupError("Video no encontrado.")
    stored = job_tracker.format_paths(job).get(format)
    path = resolve_v3_job_output(stored) if stored else None
    if path is None:
        raise ValueError(f"No hay una grabación completa disponible en {format}.")
    return path


def _asset(draft: dict, index: int) -> Path:
    if not _id.fullmatch(draft["id"]) or not 1 <= index <= len(draft["parts"]):
        raise LookupError("Parte no encontrada.")
    layout = layout_for_settings(settings)
    folder = layout.renders_dir / "_publication-series" / draft["id"]
    return checked_profile_path(
        folder / f"part-{index:02d}.mp4", layout.renders_dir, layout.root, allow_external=True,
    )


def _signature(path: Path) -> list:
    stat = path.stat()
    return [str(path), stat.st_size, stat.st_mtime_ns, stat.st_ino]


def media(draft: dict, index: int) -> Path:
    if not 1 <= index <= len(draft["parts"]):
        raise LookupError("Parte no encontrada.")
    if draft["state"] != "ready":
        raise ValueError("La serie aún no está lista.")
    if draft["split"]:
        path = _asset(draft, index)
    else:
        path = _source(draft["job_id"], draft["format"])
        if _signature(path) != draft["source"]:
            raise ValueError("La grabación cambió. Prepara una nueva versión.")
    if not path.is_file():
        raise LookupError("La parte ya no está disponible.")
    return path


def public(draft: dict) -> dict:
    return {key: value for key, value in draft.items() if key not in {"source", "audio", "owner"}}


async def _capabilities(data: dict, facade) -> dict:
    platform = data["platform"]
    alias = data["account_alias"]
    if data.get("target_id") or platform in {"facebook", "instagram"}:
        account = next((a for a in facade.list_accounts()
                        if a["platform"] == platform and a["alias"] == alias and a["status"] == "ok"), None)
        if account is None or data.get("target_id") and str(account.get("target_id")) != data["target_id"]:
            raise ValueError("La cuenta seleccionada ya no coincide con el destino configurado.")
        if platform in {"facebook", "instagram"}:
            expected = "16x9" if platform == "facebook" else "9x16"
            if data["format"] != expected or data["split"]:
                raise ValueError(f"Para {platform} selecciona el video completo en {expected}.")
            return {"max_duration_ms": None, "privacy": ["public"]}
    return await facade.video_series_capabilities(platform, alias)


async def preview(data: dict, facade, owner: str | None = None) -> dict:
    source = _source(data["job_id"], data["format"])
    signature = _signature(source)
    info = await inspect_video(source)
    if _signature(source) != signature:
        raise ValueError("La grabación cambió durante el análisis.")
    capabilities = await _capabilities(data, facade)
    vertical = info["width"] <= info["height"]
    if data["format"] == "9x16" and not vertical:
        raise ValueError("La grabación seleccionada no es vertical.")
    short = data["platform"] == "youtube" and vertical and (data["split"] or info["duration_ms"] <= 180000)
    if data["platform"] == "youtube" and data["split"] and not vertical:
        raise ValueError("Selecciona la grabación 9:16 para preparar Shorts.")
    limit = 180000 if short else capabilities["max_duration_ms"]
    recommended_target = min(data["target_seconds"] * 1000, (limit - 200) if limit else 600000)
    intervals = cuts(info["duration_ms"], count=data["count"], target_ms=recommended_target,
                     boundaries=data["boundaries_ms"]) if data["split"] else [(0, info["duration_ms"])]
    issues = [f"La parte {i} supera la duración admitida."
              for i, (start, end) in enumerate(intervals, 1)
              if limit and end - start > limit - (100 if data["split"] else 0)]
    if issues and data["split"] and limit:
        minimum = (info["duration_ms"] + limit - 101) // (limit - 100)
        issues.append(f"Usa al menos {minimum} partes o ajusta los cortes.")
    return {
        "title": (job_tracker.get(data["job_id"]) or {}).get("title"),
        "job_id": data["job_id"], "format": data["format"], "platform": data["platform"],
        "account_alias": data["account_alias"], "source": signature, "owner": owner,
        **({"target_id": data["target_id"]} if data.get("target_id") else {}),
        "split": data["split"], "short": short, "audio": info["audio"], "duration_ms": info["duration_ms"],
        "parts": [{"number": i, "start_ms": start, "end_ms": end, "duration_ms": end - start}
                  for i, (start, end) in enumerate(intervals, 1)],
        "capabilities": capabilities, "issues": issues,
    }


async def _build(draft: dict) -> None:
    series_id = draft["id"]
    store = documents("video_series")
    try:
        async with coordination("video_series_build"):
            latest = get(series_id)
            if latest["state"] != "preparing":
                return
            async with heavy_work_slot("video_series", series_id):
                source = _source(draft["job_id"], draft["format"])
                if _signature(source) != draft["source"]:
                    raise ValueError("La grabación cambió. Prepara una nueva versión.")
                for part in draft["parts"]:
                    destination = _asset(draft, part["number"])
                    if destination.is_file():
                        continue
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    free = shutil.disk_usage(destination.parent).free
                    if free < max(512 * 1024**2, source.stat().st_size):
                        raise ValueError("Espacio insuficiente para preparar los clips.")
                    await make_clip(source, destination, part["start_ms"], part["end_ms"], audio=draft["audio"])
                    result = await inspect_video(destination)
                    limit = 180000 if draft["short"] else draft["capabilities"]["max_duration_ms"]
                    if (limit and result["duration_ms"] > limit) or _signature(source) != draft["source"]:
                        destination.unlink()
                        raise ValueError("La grabación cambió o un clip supera la duración admitida.")
                await store.aput(series_id, {**draft, "state": "ready"})
    except Exception as exc:
        logger.warning("video_series_prepare_failed", series_id=series_id, error=str(exc))
        message = str(exc) if isinstance(exc, ValueError) else "No se pudieron preparar los clips."
        await store.aput(series_id, {**draft, "state": "failed", "error": message})


async def prepare(data: dict, facade, owner: str | None = None) -> dict:
    draft = await preview(data, facade, owner)
    if draft["issues"]:
        raise ValueError(" ".join(draft["issues"]))
    series_id = _digest({key: draft[key] for key in (
        "job_id", "account_alias", "platform", "format", "source", "parts", "split", "owner",
    )})
    if draft.get("target_id"):
        series_id = _digest([series_id, draft["target_id"]])
    store = documents("video_series")
    async with coordination("video_series_draft"):
        existing = store.get(series_id)
        if existing and existing["state"] == "ready":
            try:
                for part in existing["parts"]:
                    media(existing, part["number"])
            except (LookupError, ValueError):
                pass
            else:
                return existing
        draft.update(id=series_id, state="preparing" if draft["split"] else "ready")
        await store.aput(series_id, draft)
        if draft["split"] and series_id not in _tasks:
            task = asyncio.create_task(_build(draft))
            _tasks[series_id] = task
            task.add_done_callback(lambda _: _tasks.pop(series_id, None))
    return draft


def dates(draft: dict, settings: dict) -> list[dict]:
    first = settings["first"]
    if first is None and settings["overrides"]:
        raise ValueError("Indica la fecha inicial antes de personalizar otras partes.")
    if first is None:
        first = datetime.now(timezone.utc).isoformat()
    rows = calendar(len(draft["parts"]), settings["timezone"], first,
                    settings["interval_minutes"], settings["overrides"])
    zone = ZoneInfo(settings["timezone"])
    return [
        {"number": i, "at": stamp.isoformat(), "local": stamp.astimezone(zone).isoformat(), "manual": manual}
        for i, (stamp, manual) in enumerate(rows, 1)
    ]


async def admission(draft: dict, settings: dict, facade) -> tuple[list[dict], str]:
    existing = queue_repository.series_entries(draft["id"])
    if existing:
        request_key = _digest(settings)
        if existing[0].series_request != request_key:
            raise ValueError("Esta serie ya está en cola. Edita las fechas pendientes en Programación.")
        return [], request_key
    rows = dates(draft, settings)
    if not job_tracker.get_summary(draft["job_id"]):
        raise ValueError("El video aún no tiene textos de publicación.")
    capabilities = await _capabilities(draft, facade)
    if settings["privacy"] not in capabilities["privacy"]:
        raise ValueError("La cuenta no admite la visibilidad seleccionada.")
    limit = 180000 if draft["short"] else capabilities["max_duration_ms"]
    for part in draft["parts"]:
        path = media(draft, part["number"])
        if limit and (await inspect_video(path))["duration_ms"] > limit:
            raise ValueError(f"La parte {part['number']} supera la duración admitida por la cuenta.")
    if settings["first"] is not None and datetime.fromisoformat(rows[0]["at"]) < datetime.now(timezone.utc) - timedelta(seconds=5):
        raise ValueError("La primera publicación debe tener una fecha futura.")
    return rows, _digest(settings)


async def submit(draft: dict, settings: dict, facade) -> list:
    rows, token = await admission(draft, settings, facade)
    return await queue_repository.enqueue_series(draft, rows, settings, token)


async def adjust(draft: dict, part: int, at: str | None) -> list:
    entries = queue_repository.series_entries(draft["id"])
    selected = next((item for item in entries if item.series_part == part), None)
    if selected is None:
        raise LookupError("Parte programada no encontrada.")
    zone = ZoneInfo(selected.series_timezone)
    stamp = local_time(at, zone) if at else None
    return await queue_repository.adjust_series(entries, part, stamp)
