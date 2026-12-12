"""Validate and schedule existing packaged renders through the shared publication queue."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core import job_tracker
from src.core.data import collection
from src.core.explainer.batches import scheduled_time
from src.core.explainer.catalog import get_video
from src.core.explainer.runtime import named_lock
from src.core.metadata import copy_for_platform
from src.schedule.application import workflows
from src.schedule.adapters import nodemotion
from src.schedule.application.inventory import canonical_category
from src.schedule.application.recordings import recording_revision

Privacy = Literal["private", "unlisted", "public"]


class PublicationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str | None = Field(default=None, min_length=1, max_length=200)
    job_id: str = Field(min_length=1, max_length=250)
    publish_at: str
    timezone: str = "America/La_Paz"
    targets: list[workflows.WorkflowTarget] = Field(min_length=1, max_length=50)
    privacy: Privacy = "private"
    grace_minutes: int | None = Field(default=None, ge=0, le=10080)

    @model_validator(mode="after")
    def normalize_dates(self):
        try:
            ZoneInfo(self.timezone)
            self.publish_at = scheduled_time(self.publish_at, self.timezone).isoformat()
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Zona horaria desconocida") from exc
        identities = {(target.platform, target.account_alias, target.format) for target in self.targets}
        if len(identities) != len(self.targets):
            raise ValueError("No repitas un canal con el mismo formato")
        return self


class PublicationPreview(BaseModel):
    eligible: bool
    reasons: list[str]
    job_id: str
    video_id: str | None = None
    title: str | None = None
    publish_at: str
    timezone: str
    targets: list[workflows.WorkflowTarget]
    privacy: Privacy
    grace_minutes: int | None = None


def _accounts(publisher_getter) -> dict[tuple[str, str], dict]:
    if publisher_getter is None:
        return {}
    try:
        return {(row["platform"], row["alias"]): row for row in publisher_getter().list_accounts()}
    except Exception:
        # The preview reports unavailable destinations without exposing provider internals.
        return {}


def list_accounts(publisher_getter) -> list[dict]:
    return [{"platform": platform, "account_alias": alias, "display_name": row.get("name") or alias,
             "status": "active" if row.get("status") == "ok" else row.get("status", "unknown")}
            for (platform, alias), row in _accounts(publisher_getter).items()]


def _inspect(job_id: str, targets: list[workflows.WorkflowTarget], publisher_getter) -> tuple[dict, dict, list[str]]:
    job = job_tracker.get(job_id)
    if job is None or job.get("stage") not in {"packaged", "published"}:
        return {}, {}, ["El render no está disponible en Biblioteca."]
    reasons = []
    summary = job_tracker.get_summary(job_id)
    if summary is None:
        reasons.append("El paquete editorial del render no está disponible.")
    motion = nodemotion.is_motion_job(job)
    motion_links, motion_excluded = nodemotion.job_index() if motion else ({}, set())
    video_id = (job.get("draft_id") or motion_links.get(job_id)) if motion else (
        job.get("video_id") or (summary or {}).get("video_id"))
    revision = None
    if job_id in motion_excluded:
        reasons.append("La grabación corresponde a una revisión anterior de NodeMotion.")
    if video_id and not motion:
        video = get_video(video_id)
        if job.get("locale", "es-419") != "es-419":
            from src.schedule.application.language_publications import validate_recording
            try:
                validate_recording(job)
            except ValueError as exc:
                reasons.append(str(exc))
            revision = job.get("revision")
        elif not video or not video.publish_ready:
            reasons.append("El video necesita completar la revisión editorial.")
        elif job.get("locale", "es-419") != video.locale or job.get("revision") != video.revision:
            reasons.append("La revisión del render ya no coincide con el video aprobado.")
        elif not video.rendered:
            reasons.append("El render ya no figura como vigente para esta revisión.")
        else:
            revision = recording_revision(video)
    accounts = _accounts(publisher_getter)
    files = job_tracker.format_paths(job)
    snapshot = {"video_id": video_id, "revision": revision, "files": {}, "accounts": {}}
    for target in targets:
        platform, alias, fmt = target.platform, target.account_alias, target.format
        label = f"{platform}:{alias}"
        account = accounts.get((platform, alias))
        if not account or account.get("status") not in {"ok", "active"}:
            reasons.append(f"La cuenta {label} no está conectada.")
        else:
            snapshot["accounts"][label] = account.get("target_id") or alias
        if (platform in {"instagram", "tiktok"} and fmt != "9x16") or (platform == "facebook" and fmt != "16x9"):
            reasons.append(f"{label} no admite el formato {fmt} para esta publicación.")
        if target.privacy is not None and platform != "youtube":
            reasons.append(f"{label} no admite elegir privacidad desde Programación.")
        if path := files.get(fmt):
            try:
                stamp = Path(path).stat()
                if Path(path).is_file() and stamp.st_size:
                    snapshot["files"][fmt] = [stamp.st_size, stamp.st_mtime_ns]
            except OSError:
                pass
        if fmt not in snapshot["files"]:
            reasons.append(f"Falta el archivo {fmt} para {label}.")
        if summary:
            copy = copy_for_platform(summary, "youtube_shorts" if platform == "youtube" and fmt == "9x16" else platform)
            if not copy.title and not copy.description:
                reasons.append(f"Faltan los textos del paquete editorial para {label}.")
    return job, snapshot, list(dict.fromkeys(reasons))


def preview_publication(body: PublicationRequest, publisher_getter) -> PublicationPreview:
    job, snapshot, reasons = _inspect(body.job_id, body.targets, publisher_getter)
    if scheduled_time(body.publish_at) < datetime.now(timezone.utc):
        reasons.append("La fecha de publicación ya pasó.")
    return PublicationPreview(eligible=not reasons, reasons=reasons, job_id=body.job_id,
        title=job.get("title"), video_id=snapshot.get("video_id"), publish_at=body.publish_at,
        timezone=body.timezone, targets=body.targets, privacy=body.privacy, grace_minutes=body.grace_minutes)


def verify_saved_publication(row: dict, publisher_getter) -> None:
    targets = [workflows.WorkflowTarget.model_validate(target) for target in row["targets"]]
    _, snapshot, reasons = _inspect(row["scheduled_job_id"], targets, publisher_getter)
    if reasons:
        raise ValueError(" ".join(reasons))
    if snapshot != row.get("publication_snapshot"):
        raise ValueError("La revisión, archivo o cuenta cambió desde la confirmación. Revisa la publicación.")


async def create_publication(body: PublicationRequest, publisher_getter, *, origin: str, actor: str | None) -> dict:
    if not body.request_id:
        raise ValueError("request_id es obligatorio")
    fingerprint = hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()
    async with named_lock("workflow-dispatch"):
        rows = workflows._rows()
        existing = rows.first({"publication_request_id": body.request_id})
        if existing:
            if existing.get("publication_request_hash") != fingerprint:
                raise ValueError("request_id ya pertenece a otra publicación")
            return existing
        job, snapshot, reasons = _inspect(body.job_id, body.targets, publisher_getter)
        if scheduled_time(body.publish_at) < datetime.now(timezone.utc):
            reasons.append("La fecha de publicación ya pasó.")
        if reasons:
            raise ValueError(" ".join(reasons))
        selections = {(target.platform, target.account_alias, target.format) for target in body.targets}
        for row in rows.list({"scheduled_job_id": body.job_id}):
            if row.get("state") == "cancelled" or not row.get("publish_at"):
                continue
            previous = {(target["platform"], target["account_alias"], target["format"]) for target in row.get("targets", [])}
            if previous & selections:
                raise ValueError("El render ya tiene una publicación para ese destino")
        for entry in collection("queue_entries").list({"job_id": body.job_id}):
            if entry.get("status") != "cancelled" and (entry["platform"], entry["account_alias"], entry.get("format")) in selections:
                raise ValueError("La cola ya tiene una entrega del render para ese destino")
        existing_episode = next((row for row in rows.list({"scheduled_job_id": body.job_id, "dispatch_version": 2})
            if row.get("record_state") == "done" and row.get("state") in {"rendered", "pending_channels"}
            and not row.get("queue_entry_ids") and not row.get("targets")), None)
        targets = [target.model_dump(exclude_none=True) for target in body.targets]
        patch = {"publication_request_id": body.request_id, "publication_request_hash": fingerprint,
                 "publication_only": True, "publication_snapshot": snapshot, "publish_at": body.publish_at,
                 "grace_minutes": body.grace_minutes, "targets": targets, "privacy": body.privacy,
                 "state": "rendered", "publish_state": "scheduled"}
        # Exclude the selected artifact from previously enabled recurring fill while it is reserved.
        await collection("jobs").update(body.job_id, {"publication_hold": True,
            "publication_hold_reason": "Explicit stage schedule; selected channels only"})
        if existing_episode:
            return await workflows._update(existing_episode["workflow_id"], **patch)
        now = datetime.now(timezone.utc).isoformat()
        key = hashlib.sha256(f"publication:{body.request_id}".encode()).hexdigest()[:20]
        row = {**patch, "workflow_id": key, "origin": origin, "actor": actor, "version": 1, "dispatch_version": 2,
               "topic": job.get("title") or body.job_id, "category_path": canonical_category(job.get("category")), "design": job.get("design"),
               "video_id": snapshot.get("video_id"), "record_state": "done", "scheduled_job_id": body.job_id,
               "timezone": body.timezone, "queue_entry_ids": [], "created_at": now, "updated_at": now}
        await rows.insert(row)
        return row


class PublicationCandidate(BaseModel):
    job_id: str
    video_id: str | None = None
    title: str
    category: str | None = None
    design_id: str | None = None
    formats: list[str]
    eligible: bool
    reason: str | None = None
    updated_at: str | None = None


class PublicationCandidatePage(BaseModel):
    candidates: list[PublicationCandidate]
    total: int
    offset: int
    limit: int


def candidate_rows(*, query: str | None = None, category: str | None = None,
                   include_blocked: bool = False, pending_only: bool = False) -> list[PublicationCandidate]:
    from src.schedule.application.agenda import matches_category

    rows = []
    term = (query or "").strip().casefold()
    records = sorted(collection("jobs").list(), key=lambda row: row.get("updated_at") or row.get("created_at") or "", reverse=True)
    used = set()
    if pending_only:
        used.update(row.get("scheduled_job_id") for row in workflows.list_workflows()
                    if row.get("state") != "cancelled" and row.get("publish_at") and row.get("targets"))
        used.update(row.get("job_id") for row in collection("queue_entries").list()
                    if row.get("status") in {"queued", "publishing", "published", "failed", "outcome_unknown"})
    seen = set()
    motion_links = None
    motion_excluded = None
    videos = {}
    for record in records:
        if pending_only and (record.get("stage") != "packaged" or record["job_id"] in used):
            continue
        if record.get("stage") not in {"packaged", "published"}:
            continue
        title = record.get("title") or record["job_id"]
        record_category = canonical_category(record.get("category"))
        if not matches_category(record_category, category):
            continue
        if term and term not in " ".join((title, record_category or "", record.get("design") or "")).casefold():
            continue
        files = job_tracker.format_paths(record)
        formats = [fmt for fmt, path in files.items() if fmt in {"16x9", "9x16"} and path and Path(path).is_file()]
        reason = None
        motion = record_category in {"node_motion/letras", "node_motion/promos"}
        if record_category == "node_motion/fondos":
            continue
        if motion:
            if motion_links is None:
                motion_links, motion_excluded = nodemotion.job_index()
            if record["job_id"] in motion_excluded:
                continue
            video_id = record.get("draft_id") or motion_links.get(record["job_id"])
        else:
            video_id = record.get("video_id")
        if not formats:
            reason = "El video no tiene un archivo vigente."
        elif job_tracker.get_summary(record["job_id"]) is None:
            reason = "El paquete editorial del render no está disponible."
        elif video_id and not motion:
            if video_id not in videos:
                videos[video_id] = get_video(video_id)
            video = videos[video_id]
            if record.get("locale", "es-419") != "es-419":
                from src.schedule.application.language_publications import validate_recording
                try:
                    validate_recording(record)
                except ValueError as exc:
                    reason = str(exc)
            elif not video or not video.publish_ready or not video.rendered or record.get("revision") != video.revision:
                reason = "La revisión del video o de sus textos requiere atención."
        identity = video_id or record["job_id"]
        if pending_only and (reason or identity in seen):
            continue
        if not reason or include_blocked:
            seen.add(identity)
            rows.append(PublicationCandidate(job_id=record["job_id"], video_id=video_id, title=title,
                category=record_category, design_id=record.get("design"), formats=formats,
                eligible=reason is None, reason=reason, updated_at=record.get("updated_at") or record.get("created_at")))
    return rows


def list_candidates(*, query: str | None, category: str | None, include_blocked: bool,
                    offset: int, limit: int, pending_only: bool = False) -> PublicationCandidatePage:
    from src.core.content_registry import recording_catalog_snapshot
    from src.core.explainer.production_templates import catalog_definition_snapshot

    with catalog_definition_snapshot(), recording_catalog_snapshot():
        rows = candidate_rows(query=query, category=category, include_blocked=include_blocked, pending_only=pending_only)
    return PublicationCandidatePage(candidates=rows[offset:offset + limit], total=len(rows), offset=offset, limit=limit)
