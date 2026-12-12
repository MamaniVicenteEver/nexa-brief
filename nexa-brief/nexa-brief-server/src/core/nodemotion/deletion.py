"""Resolve all revisions of a NodeMotion project before removing any of them."""

from pathlib import Path

from src.core import drafts
from src.core.data import collection, documents
from src.core.nodemotion.promo.prompts import TEMPLATES
from src.core.prepared_video_deletion import (
    ACTIVE, DeletionError, Inventory, identifier, profile, render_roots, rows,
)
from src.core.task_ownership import task_is_owned


def _drafts_in(row: dict) -> set[str]:
    return {identifier(value) for value in [row.get("draft_id"), *(row.get("draft_history") or [])] if value}


def inventory(kind: str, ident: str) -> Inventory:
    layout = profile()
    sessions = collection("promo_chat_sessions")
    session = sessions.get(ident) if kind == "promo" else None
    if kind == "promo" and session is None:
        raise DeletionError("Sesión de promo no encontrada.", 404)
    draft_ids = _drafts_in(session) if session is not None else {ident}
    plan = Inventory("Proyecto de NodeMotion", draft_ids | {ident})
    for row in sessions.list():
        if (kind != "promo" or row["session_id"] != ident) and _drafts_in(row) & draft_ids:
            raise DeletionError("Este borrador pertenece a una sesión de promo. Elimina la sesión completa.")
    if session is not None:
        if len(ident) != 32 or any(c not in "0123456789abcdef" for c in ident):
            raise DeletionError("Identidad de sesión inválida.")
        plan.title = str(session.get("title") or session.get("template_id") or plan.title)
        if (session.get("state") in ACTIVE and not session.get("archived_at")) or task_is_owned("promo-chat", ident):
            plan.blockers.add("Espera a que termine la preparación de la promo.")
        plan.add_project(layout.sandbox_dir / "nodemotion" / ident)
        plan.drop("promo_chat_sessions", session)

    job_ids = set()
    for draft_id in sorted(draft_ids):
        record = collection("drafts").get(draft_id)
        job = documents("draft_jobs").get(draft_id)
        if not record:
            if kind == "draft":
                raise DeletionError("Borrador no encontrado.", 404)
            if job is None:
                # Old draft deletion may have discarded the only job pointer.
                raise DeletionError("Falta el registro de una revisión; hay que reconciliarla antes de eliminar.")
        else:
            template_id = record.get("template_id") or ""
            if (record.get("original") or
                    (template_id not in TEMPLATES and not template_id.startswith("lyrics-"))):
                raise DeletionError("Solo se pueden eliminar proyectos propios de NodeMotion.")
            if kind == "draft" or session.get("draft_id") == draft_id:
                plan.title = str(record.get("name") or plan.title)
            if record.get("status") in ACTIVE or drafts.is_running(draft_id):
                plan.blockers.add("Hay una tarea activa en una revisión del proyecto.")
            if record.get("status") == "rendered":
                plan.blockers.add("El proyecto ya tiene un video grabado.")
            plan.drop("drafts", record)
        plan.docs.add(("draft_jobs", draft_id))
        if job is None:
            if record and (record.get("preview_url") or record.get("status") in {"prepared", "preview_ready"}):
                raise DeletionError("Faltan los archivos registrados del borrador.")
            continue
        job_id = identifier(job["job_id"])
        job_ids.add(job_id)
        plan.identity.add(job_id)
        artifacts = job.get("artifacts") or {}
        if any(artifacts.get(field) for field in ("youtube_video_path", "reels_video_path", "tiktok_video_path")):
            plan.blockers.add("El proyecto ya tiene un video grabado.")
        for field, roots in {
            "output_dir": (layout.productions_dir / "nodemotion",),
            "log_dir": (layout.logs_dir / "jobs",),
            "render_dir": render_roots(layout),
        }.items():
            value = artifacts.get(field)
            if value:
                target = Path(value)
                if target.name != job_id or not any(target.is_relative_to(root) for root in roots):
                    raise DeletionError("Una carpeta del borrador no coincide con el trabajo registrado.")
                (plan.add_project if field == "output_dir" else plan.add)(target)
        plan.add(layout.logs_dir / "jobs" / job_id)
        for root in render_roots(layout):
            plan.add(root / "videos" / "nodemotion" / job_id)
            plan.add(root / job_id)
    linked = rows("jobs", job_id=job_ids, draft_id=draft_ids)
    for row in linked:
        job_ids.add(identifier(row["job_id"]))
        plan.drop("jobs", row)
        if row.get("stage") not in {"failed", "pending", "html_generated", "prompt_built"}:
            plan.blockers.add("El proyecto tiene una grabación en curso o registrada.")
        if any(str(p).lower().endswith(".mp4") for p in (row.get("file_paths") or {}).values()):
            plan.blockers.add("El proyecto ya tiene un video grabado.")
    for path in plan.targets:
        if path.is_dir() and path.name in job_ids:
            if any(p.is_file() for p in path.rglob("video.mp4")) or any(
                (path / name).is_file() for name in ("youtube_video.mp4", "reels_video.mp4", "tiktok_video.mp4")
            ):
                plan.blockers.add("El proyecto ya tiene un video grabado.")
    plan.metadata(job_ids, job_ids, job_ids)
    return plan
