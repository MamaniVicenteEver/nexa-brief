"""Registro de uso de modelos de un video: qué modelo hizo qué, cuántos tokens y cuántas vueltas.

  Perfil v1: <video>/work/usage.jsonl y <video>/usage.json.
  Perfil v2: logs/videos/<video-id>/usage-<key>.jsonl y su resumen en ese directorio.
  El proceso anfitrión registra la referencia del ledger en el índice del perfil.

Una línea:
  {"ts", "provider", "model", "role", "step", "iteration", "input_tokens", "cached_input_tokens",
   "output_tokens", "reasoning_tokens", "seconds", "ok", "billing", "note"}

provider: codex | claude | deepseek | gemini | gemini_tts | whisper | kit (comandos del kit, sin tokens).
billing: "suscripción" (CLI local: Codex con ChatGPT, Claude Code), "api" (se paga por token) o "local".
El backend escribe el mismo formato (src/core/explainer/usage.py): este archivo es la referencia.
"""
from __future__ import annotations

import datetime
import fcntl
import hashlib
import json
import logging
import pathlib
import re
import uuid

LEDGER = "work/usage.jsonl"
SUMMARY = "usage.json"
TOKEN_FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens")
BILLING = {"codex": "suscripción", "claude": "suscripción", "deepseek": "api", "gemini": "api",
           "gemini_tts": "api", "whisper": "local", "kit": "local"}
logger = logging.getLogger(__name__)


def _profile_paths(video_dir):
    """Return v2 ledger/summary paths, or None for the legacy layout.

    This resolver only reads the profile manifest through settings; it never reads
    data/ or session files. The agent can write its own video log directory.
    """
    import sys
    server = pathlib.Path(__file__).resolve().parents[5]
    if str(server) not in sys.path:
        sys.path.insert(0, str(server))
    from src.config.profile_layout import layout_for_settings
    from src.config.settings import settings

    layout = layout_for_settings(settings)
    if layout.schema_version < 2:
        return None
    video = pathlib.Path(video_dir).resolve()
    key = None
    for root, namespace in ((layout.productions_dir, "productions"), (layout.sandbox_dir, "sandbox")):
        resolved = root.resolve()
        if video != resolved and video.is_relative_to(resolved):
            rel = video.relative_to(resolved)
            if len(rel.parts) != 2 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", video.name):
                raise ValueError("Invalid video path for usage log")
            key = f"{namespace}/{rel.as_posix()}"
            break
    if key is None and layout.schema_version >= 3:
        templates = settings.templates_dir.resolve()
        if video.is_relative_to(templates):
            rel = video.relative_to(templates)
            if len(rel.parts) == 2 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", video.name):
                from src.core.explainer.production_templates import shared_demo
                registered = shared_demo(settings.templates_dir, video.name)
                if registered is not None and registered == video:
                    key = f"bundled/{rel.as_posix()}"
    if key is None:
        raise ValueError("Video is outside selected profile or is not a registered demo")
    ident = hashlib.sha256(key.encode()).hexdigest()[:24]
    log_root = layout.logs_dir.resolve()
    log_dir = layout.logs_dir / "videos" / video.name
    if not log_root.is_relative_to(layout.root.resolve()) or not log_dir.resolve().is_relative_to(log_root):
        raise ValueError("Usage log directory escapes selected profile")
    ledger, summary = log_dir / f"usage-{ident}.jsonl", log_dir / f"usage-{ident}.summary.json"
    if any(not path.resolve().is_relative_to(log_root) for path in (ledger, summary)):
        raise ValueError("Usage path escapes selected profile")
    return ledger, summary


def ledger_path(video_dir):
    paths = _profile_paths(video_dir)
    return paths[0] if paths else pathlib.Path(video_dir) / LEDGER


def summary_path(video_dir):
    paths = _profile_paths(video_dir)
    return paths[1] if paths else pathlib.Path(video_dir) / SUMMARY


async def register_reference(video_dir):
    """Host only: idempotently register the existing usage ledger in profile data."""
    paths = _profile_paths(video_dir)
    if not paths or not paths[0].is_file():
        return None
    from src.config.profile_layout import layout_for_settings
    from src.config.settings import settings
    from src.core.data import collection, coordination
    from src.core.execution_logs import register_execution_log

    layout = layout_for_settings(settings)
    ledger = paths[0].resolve()
    if not ledger.is_relative_to(layout.logs_dir.resolve()):
        raise ValueError("Usage ledger escapes profile logs")
    key = ledger.relative_to(layout.root.resolve()).as_posix()
    ident = hashlib.sha256(key.encode()).hexdigest()
    async with coordination("content-video-usage-" + ident):
        previous = collection("execution_logs").first({"key": key})
        if previous:
            return previous["log_id"]
        video = pathlib.Path(video_dir).resolve()
        from src.config.content_paths import content_key
        ref = await register_execution_log(key, kind="usage", video_id=video.name, content_key=content_key(video))
        return ref.log_id


def record(video_dir, *, provider: str, model: str = "", role: str = "", step: str = "",
           iteration: int | None = None, seconds: float = 0.0, ok: bool = True, note: str = "",
           usage_known: bool | None = None, event_id: str | None = None,
           cost_usd: float | None = None, cost_basis: str | None = None,
           provider_result_id: str | None = None, provider_usage: dict | None = None,
           cache_creation_input_tokens: int | None = None, uncached_input_tokens: int | None = None,
           **tokens) -> dict:
    """Agrega una línea al registro del video. Nunca rompe a quien llama (el registro es secundario)."""
    entry = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "provider": provider, "model": model, "role": role, "step": step,
        "iteration": iteration if iteration is not None else next_iteration(video_dir, role, step),
        **{k: int(tokens.get(k) or 0) for k in TOKEN_FIELDS},
        "seconds": round(float(seconds or 0), 2), "ok": bool(ok),
        "billing": BILLING.get(provider, ""), "note": note[:300],
        "usage_known": (any(tokens.get(key) is not None for key in TOKEN_FIELDS)
                        if usage_known is None else usage_known),
        "event_id": event_id or uuid.uuid4().hex,
        "schema_version": 2,
        "cost_usd": cost_usd, "cost_basis": cost_basis,
        "provider_result_id": provider_result_id,
        "cache_creation_input_tokens": cache_creation_input_tokens,
        "uncached_input_tokens": uncached_input_tokens,
        "provider_usage": provider_usage,
    }
    try:
        path = ledger_path(video_dir)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a+", encoding="utf-8") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            if event_id:
                fh.seek(0)
                for line in fh:
                    try:
                        existing = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(existing, dict) and existing.get("event_id") == event_id:
                        return existing
            fh.seek(0, 2)
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except (OSError, ValueError):
        logger.exception("No se pudo guardar el registro de uso")
        entry["record_error"] = True
    return entry


def entries(video_dir) -> list[dict]:
    try:
        path = ledger_path(video_dir)
    except (OSError, ValueError):
        return []
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    from src.core.explainer.usage_overlay import apply_overlay
    return apply_overlay(path, out)


def next_iteration(video_dir, role: str, step: str) -> int:
    """Vuelta número N de este rol+paso (1 la primera): así se cuentan las iteraciones solas."""
    return 1 + sum(1 for e in entries(video_dir) if e.get("role") == role and e.get("step") == step)


def _bucket() -> dict:
    return {"calls": 0, "failed": 0, "seconds": 0.0, **{k: 0 for k in TOKEN_FIELDS},
            "reported_cost_usd": None, "known_cost_calls": 0, "unknown_cost_calls": 0,
            "cost_basis": None, "cost_bases": []}


def _add(bucket: dict, e: dict) -> None:
    bucket["calls"] += 1
    bucket["failed"] += 0 if e.get("ok", True) else 1
    bucket["seconds"] = round(bucket["seconds"] + float(e.get("seconds") or 0), 2)
    for k in TOKEN_FIELDS:
        bucket[k] += int(e.get(k) or 0)
    for key in ("cache_creation_input_tokens", "uncached_input_tokens"):
        if e.get(key) is not None:
            bucket[key] = bucket.get(key, 0) + int(e[key])
    import math
    cost = e.get("cost_usd")
    if isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) and cost >= 0:
        bucket["reported_cost_usd"] = round((bucket["reported_cost_usd"] or 0) + cost, 10)
        bucket["known_cost_calls"] += 1
        if e.get("cost_basis") and e["cost_basis"] not in bucket["cost_bases"]:
            bucket["cost_bases"].append(e["cost_basis"])
        bases = bucket["cost_bases"]
        bucket["cost_basis"] = bases[0] if len(bases) == 1 else "mixed" if bases else None
    else:
        bucket["unknown_cost_calls"] += 1


def summarize(video_dir) -> dict:
    """Calcula y guarda un resumen en la ubicación del perfil, y lo devuelve."""
    rows = entries(video_dir)
    total, by_provider, by_model, by_role, iterations = _bucket(), {}, {}, {}, {}
    for e in rows:
        _add(total, e)
        _add(by_provider.setdefault(e.get("provider") or "?", _bucket()), e)
        if e.get("model"):
            _add(by_model.setdefault(f"{e.get('provider')}:{e['model']}", _bucket()), e)
        _add(by_role.setdefault(e.get("role") or "?", _bucket()), e)
        key = f"{e.get('role') or '?'}{':' + e['step'] if e.get('step') else ''}"
        iterations[key] = max(iterations.get(key, 0), int(e.get("iteration") or 1))
    paid = {p: b for p, b in by_provider.items() if BILLING.get(p) == "api"}
    summary = {
        "video": pathlib.Path(video_dir).name,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "note": ("Tokens tal como los informa cada proveedor. Codex y Claude corren con la suscripción "
                 "(CLI local). Los costos informados por CLI son estimaciones de lista, no facturas; "
                 "los costos API no informados permanecen desconocidos."),
        "totals": total,
        "api_tokens": {p: {k: b[k] for k in TOKEN_FIELDS} for p, b in paid.items()},
        "by_provider": by_provider,
        "by_model": by_model,
        "by_role": by_role,
        "iterations": dict(sorted(iterations.items())),
        "timeline": [{k: e.get(k) for k in ("ts", "provider", "model", "role", "step", "iteration", "ok", "seconds",
                                             "input_tokens", "cached_input_tokens", "cache_creation_input_tokens", "output_tokens",
                                             "reasoning_tokens", "cost_usd", "cost_basis", "provider_result_id", "usage_known", "note")} for e in rows],
    }
    target = summary_path(video_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary
