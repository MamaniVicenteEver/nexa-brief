"""Clear diagnostic files from one attempt while retaining its operational record."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from pathlib import Path

from src.adapters.data.job_output_paths import checked_profile_path
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.data import collection
from src.core.execution_logs import register_execution_log
from src.core.prepared_video_deletion import DeletionError, identifier, lock_ids
from src.core.task_ownership import TaskLease

FINISHED = frozenset({"ready", "done", "failed", "incomplete"})


def _log_locations(record: dict) -> tuple[tuple[Path, Path], ...]:
    layout = layout_for_settings(settings)
    production_id = identifier(record["production_id"])
    legacy = layout.data_dir / "explainer" / "logs"
    locations = ((legacy / f"{production_id}.log", legacy),)
    if layout.schema_version >= 2:
        video_id = identifier(record["video_id"])
        managed = layout.logs_dir / "videos" / video_id / f"{production_id}.log"
        locations = ((managed, layout.logs_dir), *locations)
    return locations


def _log_refs(record: dict) -> list[dict]:
    return collection("execution_logs").list({
        "kind": "production", "production_id": record["production_id"],
    })


def _files_for(record: dict, references: list[dict]) -> list[Path]:
    layout = layout_for_settings(settings)
    locations = _log_locations(record)
    paths = {path: root for path, root in locations}
    # A record cannot opt into deleting another location by changing its paths.
    stored = record.get("log_path")
    if stored and Path(stored) not in paths:
        raise DeletionError("La ruta del log no coincide con la producción.")
    reference_ids = {ref["log_id"] for ref in references}
    for ref in references:
        key = Path(ref.get("key") or "")
        if key.is_absolute() or layout.root / key not in paths or ref.get("video_id") != record["video_id"]:
            raise DeletionError("El índice del log no coincide con la producción.")
    if log_id := record.get("log_id"):
        indexed = collection("execution_logs").get(log_id)
        if indexed is not None and log_id not in reference_ids:
            raise DeletionError("El registro del log pertenece a otra operación.")

    sidecar_name = re.compile(rf"{re.escape(record['production_id'])}\.[0-9a-f]{{32}}\.agent\.log")
    files: set[Path] = set()
    for path, root in locations:
        checked_profile_path(path, root, layout.root)
        for other in collection("explainer_productions").list({"log_path": str(path)}):
            if other["production_id"] != record["production_id"]:
                raise DeletionError("Otra producción usa el mismo log.")
        key = path.relative_to(layout.root).as_posix()
        for other in collection("execution_logs").list({"key": key}):
            if other["log_id"] not in reference_ids:
                raise DeletionError("Otro registro usa el mismo archivo de log.")
        files.add(path)
        if path.parent.is_dir():
            for child in path.parent.glob(f"{path.stem}.*.agent.log"):
                if sidecar_name.fullmatch(child.name):
                    files.add(checked_profile_path(child, root, layout.root))
    if sidecar := record.get("agent_log_path"):
        path = Path(sidecar)
        roots = [root for base, root in locations if base.parent == path.parent]
        if not roots or not sidecar_name.fullmatch(path.name):
            raise DeletionError("La ruta del log auxiliar no coincide con la producción.")
        files.add(checked_profile_path(path, roots[0], layout.root))
    if any(path.exists() and not path.is_file() for path in files):
        raise DeletionError("Una ruta de log no corresponde a un archivo.")
    return sorted(files)


def _unlink(files: list[Path]) -> None:
    for path in files:
        path.unlink(missing_ok=True)


async def clear_history(production_id: str, expected_updated_at: str) -> None:
    production_id = identifier(production_id)
    productions = collection("explainer_productions")
    record = productions.get(production_id)
    if record is None:
        raise DeletionError("La producción no existe.", 404)
    video_id = identifier(record["video_id"])
    with lock_ids((video_id,)):
        # Hold the same lease as the producer until the files and index agree.
        lease = TaskLease("explainer", production_id)
        if not lease.acquire():
            raise DeletionError("La producción sigue en curso. Espera a que termine.")
        try:
            record = productions.get(production_id)
            if record is None:
                raise DeletionError("La producción no existe.", 404)
            if record["video_id"] != video_id or record.get("updated_at") != expected_updated_at:
                raise DeletionError("El intento cambió. Actualiza la lista y vuelve a confirmarlo.")
            if record.get("state") not in FINISHED:
                raise DeletionError("Solo se puede limpiar un intento terminado.")
            if record.get("history_cleared_at"):
                return
            refs = _log_refs(record)
            try:
                files = await asyncio.to_thread(_files_for, record, refs)
            except ValueError as exc:
                if isinstance(exc, DeletionError):
                    raise
                raise DeletionError("No se pudo validar una ruta de log del perfil.") from exc
            marked = await productions.update(production_id, {"history_cleanup_pending": True},
                                               only_if={"state": record["state"], "updated_at": expected_updated_at})
            if marked is None:
                raise DeletionError("El intento cambió. Actualiza la lista y vuelve a confirmarlo.")
            await asyncio.to_thread(_unlink, files)
            logs = collection("execution_logs")
            for row in refs:
                await logs.delete(row["log_id"])
            cleared = await productions.update(production_id, {
                "history_cleared_at": datetime.now(timezone.utc).isoformat(),
                "history_cleanup_pending": False,
                "error": None,
                "agent_report": None,
                "attempt_history": [],
                "agent_log_path": None,
                "log_id": None,
            }, only_if={"state": record["state"], "updated_at": expected_updated_at})
            if cleared is None:
                raise DeletionError("El intento cambió durante la limpieza. Actualiza la lista.")
        except OSError as exc:
            raise DeletionError("No se completó la limpieza del log. Puedes reintentar.", 500) from exc
        finally:
            lease.release()


async def reopen_history(record: dict) -> None:
    """Register a new diagnostic log before a cleared attempt resumes."""
    if not (record.get("history_cleared_at") or record.get("history_cleanup_pending")):
        return
    layout = layout_for_settings(settings)
    production_id = record["production_id"]
    path, allowed = _log_locations(record)[0]
    checked_profile_path(path, allowed, layout.root)
    log_id = None
    if layout.schema_version >= 2:
        key = path.relative_to(layout.root).as_posix()
        existing = next((ref for ref in _log_refs(record) if ref.get("key") == key
                         and ref.get("video_id") == record["video_id"]), None)
        if existing:
            log_id = existing["log_id"]
        else:
            registered = await register_execution_log(key, kind="production",
                production_id=production_id, video_id=record["video_id"])
            log_id = registered.log_id
    await collection("explainer_productions").update(production_id, {
        "log_path": str(path), "log_id": log_id, "history_cleared_at": None,
        "history_cleanup_pending": False,
    })
