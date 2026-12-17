"""Recording inventory, previews, and batches backed by workflow episodes."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core import job_tracker
from src.core.data import collection
from src.core.explainer.batches import scheduled_time
from src.core.explainer.catalog import get_video, list_videos
from src.core.explainer.runtime import named_lock
from src.core.explainer.native_playback import RECORDING_FORMATS
from src.core.schedule.night_recording import window_end
from src.core.schedule.operational_status import REASONS
from src.core.schedule.recovery import DEFAULT_RECOVERY_UNTIL, recovery_time
from src.schedule.adapters import nodemotion
from src.schedule.application import workflows
from src.schedule.application.agenda import matches_category

RenderFormat = Literal["16x9", "9x16"]
FORMATS: tuple[RenderFormat, ...] = ("16x9", "9x16")


class RecordingCandidate(BaseModel):
    candidate_id: str
    video_id: str
    title: str
    category: str
    design_id: str
    status: str
    eligible: bool
    reason: str | None = None
    formats: list[RenderFormat] = Field(default_factory=lambda: list(FORMATS))
    thumbnail_url: str | None = None
    reusable_job_id: str | None = None
    workflow_id: str | None = None
    motion_revision: str | None = Field(default=None, exclude=True)
    demo: bool = False


class CandidatePage(BaseModel):
    candidates: list[RecordingCandidate]
    total: int
    offset: int
    limit: int


class RecordingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str | None = Field(default=None, min_length=1, max_length=200)
    candidate_ids: list[str] = Field(min_length=1, max_length=100)
    record_at: str
    timezone: str = "America/La_Paz"
    overnight: bool = False
    recovery_until: str | None = None
    formats: list[RenderFormat] = Field(default_factory=lambda: ["9x16"], min_length=1, max_length=2)

    @model_validator(mode="after")
    def normalize_dates(self):
        if len(set(self.candidate_ids)) != len(self.candidate_ids):
            raise ValueError("No repitas un video en el lote")
        if len(set(self.formats)) != len(self.formats):
            raise ValueError("No repitas un formato en el lote")
        try:
            ZoneInfo(self.timezone)
            self.record_at = scheduled_time(self.record_at, self.timezone).isoformat()
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Zona horaria desconocida") from exc
        if self.recovery_until is not None and not self.overnight:
            raise ValueError("Selecciona la franja nocturna antes de habilitar su recuperación.")
        recovery_time(self.recovery_until)
        if self.overnight and (self.formats != ["9x16"] or window_end(datetime.fromisoformat(self.record_at), self.timezone) is None):
            raise ValueError("El lote nocturno requiere 9:16 y una hora entre las 23:00 y las 05:00")
        return self

    @property
    def effective_recovery_until(self) -> str | None:
        if self.overnight and "recovery_until" not in self.model_fields_set:
            return DEFAULT_RECOVERY_UNTIL
        return self.recovery_until


class RecordingPreview(BaseModel):
    items: list[RecordingCandidate]
    eligible_count: int
    excluded_count: int
    record_at: str
    timezone: str
    formats: list[RenderFormat]
    overnight: bool = False
    recovery_until: str | None = None


class RecordingMember(BaseModel):
    candidate_id: str
    workflow_id: str | None = None
    record_at: str
    status: str
    reason: str | None = None
    reusable_job_id: str | None = None
    next_check_at: str | None = None


class RecordingBatch(BaseModel):
    batch_id: str
    state: str
    items: list[RecordingMember]
    record_at: str
    timezone: str
    formats: list[RenderFormat]
    created_at: str
    updated_at: str
    overnight: bool = False
    recovery_until: str | None = None


def recording_revision(video) -> str:
    from src.core.explainer.producer import _script_hash

    if not hasattr(video, "path"):
        return getattr(video, "revision", None) or ""
    return ":".join((video.locale, video.revision or "", _script_hash(video.path) or ""))


def _candidate_id(video_id: str) -> str:
    return hashlib.sha256(f"recording:{video_id}".encode()).hexdigest()[:24]


def _ready_jobs(video, formats: list[RenderFormat], jobs: list[dict]) -> str | None:
    if not video.rendered:
        return None
    for job in jobs:
        if job.get("stage") not in {"packaged", "published"} or job.get("video_id") != video.video_id:
            continue
        if job.get("locale", "es-419") != video.locale or job.get("revision") != video.revision:
            continue
        paths = job_tracker.format_paths(job)
        if all(paths.get(fmt) and Path(paths[fmt]).is_file() for fmt in formats):
            return job["job_id"]
    return None


def _poster(video) -> str | None:
    from src.config.content_paths import content_key, preview_directory

    if not video.has_poster:
        return None
    try:
        key = content_key(preview_directory(video.path) / "poster.jpg")
    except ValueError:
        return None
    return f"/api/v1/explainer/files/{quote(key, safe='/')}"


def _inventory(recorder, formats: list[RenderFormat]) -> list[RecordingCandidate]:
    # The catalogue resolves the same design definitions for many videos.
    # Share them only during this scan; the next request sees later changes.
    from src.core.explainer.production_templates import catalog_definition_snapshot

    from src.core.content_registry import recording_catalog_snapshot

    with catalog_definition_snapshot(), recording_catalog_snapshot():
        return _inventory_snapshot(recorder, formats)


def _inventory_snapshot(recorder, formats: list[RenderFormat]) -> list[RecordingCandidate]:
    active = {job.video_id for job in recorder.list_jobs(active=True)
              if getattr(getattr(job, "state", None), "value", None) in {"queued", "rendering", "publishing"}}
    reservations = {
        row["video_id"]: row["workflow_id"] for row in workflows.list_workflows()
        if row.get("video_id") and row.get("record_state") in {"scheduled", "waiting_preparation", "dispatching", "recording"}
        and row.get("state") not in {"cancelled", "attention"}
    }
    jobs = collection("jobs").list()
    # Newest ready render wins when there are several recordings for the same revision.
    jobs = sorted(jobs, key=lambda row: row.get("created_at", ""), reverse=True)
    candidates = []
    for video in list_videos():
        if video.demo:
            continue
        workflow_id = reservations.get(video.video_id)
        allowed = list(RECORDING_FORMATS.get(video.design) or FORMATS)
        reusable = _ready_jobs(video, formats, jobs) if video.ready and not workflow_id else None
        if workflow_id:
            status, reason = "reserved", "El video ya tiene una grabación programada."
        elif video.video_id in active:
            status, reason = "in_progress", "El video se está grabando."
        elif not video.ready:
            status, reason = "needs_review", "La revisión vigente del video aún no está lista para grabar."
        elif not set(formats) <= set(allowed):
            status, reason = "unsupported_format", "El diseño no admite todos los formatos elegidos."
        elif reusable:
            status, reason = "reusable", None
        else:
            status, reason = "ready", None
        candidates.append(RecordingCandidate(
            candidate_id=_candidate_id(video.video_id), video_id=video.video_id,
            title=video.title or video.topic or video.video_id, category=video.category_path,
            design_id=video.design, status=status, eligible=reason is None, reason=reason,
            workflow_id=workflow_id, reusable_job_id=reusable, formats=allowed,
            thumbnail_url=_poster(video),
        ))
    for draft in nodemotion.list_drafts():
        reservation = reservations.get(draft.draft_id)
        if reservation:
            status, reason = "reserved", "El proyecto ya tiene una grabación programada."
        elif draft.state != "ready":
            status = draft.state
            reason = draft.reason or "El proyecto requiere una revisión en Studio."
        elif not set(formats) <= set(draft.formats):
            status, reason = "unsupported_format", "La plantilla no admite todos los formatos elegidos."
        else:
            status, reason = "ready", None
        candidates.append(RecordingCandidate(
            candidate_id=_candidate_id(draft.draft_id), video_id=draft.draft_id, title=draft.title,
            category=draft.category, design_id=draft.design, status=status, reason=reason,
            eligible=reason is None, formats=list(draft.formats), workflow_id=reservation,
            motion_revision=draft.revision, demo=draft.demo,
        ))
    return sorted(candidates, key=lambda item: (item.category, item.title.casefold(), item.candidate_id))


def list_candidates(recorder, *, query: str | None, category: str | None, include_blocked: bool,
                    offset: int, limit: int, ready_only: bool = False) -> CandidatePage:
    term = (query or "").strip().casefold()
    from src.schedule.application.inventory import recording_candidates

    candidates = [
        row for row in recording_candidates(recorder)
        if (include_blocked or row.eligible) and (not ready_only or row.status == "ready")
        and matches_category(row.category, category)
        and (not term or term in " ".join((row.title, row.category, row.design_id, row.video_id)).casefold())
    ]
    return CandidatePage(candidates=candidates[offset:offset + limit], total=len(candidates), offset=offset, limit=limit)


def _supports_overnight(video) -> bool:
    return bool(video and video.design == "cara-a-cara" and video.duration_seconds)


def preview_recording(body: RecordingRequest, recorder) -> RecordingPreview:
    by_id = {item.candidate_id: item for item in _inventory(recorder, body.formats)}
    items = [by_id.get(candidate_id) or RecordingCandidate(
        candidate_id=candidate_id, video_id="", title="", category="", design_id="", status="missing",
        eligible=False, reason="El candidato ya no está disponible.", formats=[],
    ) for candidate_id in body.candidate_ids]
    if scheduled_time(body.record_at) < datetime.now(timezone.utc):
        items = [item.model_copy(update={"eligible": False, "reason": "La fecha de grabación ya pasó."})
                 if item.eligible else item for item in items]
    if body.overnight:
        for index, item in enumerate(items):
            if item.eligible:
                video = get_video(item.video_id) if item.design_id == "cara-a-cara" else None
                if not _supports_overnight(video):
                    items[index] = item.model_copy(update={
                        "eligible": False, "reason": "Este video aún no tiene HyperFrames nocturno verificado.",
                    })
    eligible = sum(item.eligible for item in items)
    return RecordingPreview(items=items, eligible_count=eligible, excluded_count=len(items) - eligible,
                            record_at=body.record_at, timezone=body.timezone, formats=body.formats,
                            overnight=body.overnight, recovery_until=body.effective_recovery_until)


def _batch_row(batch_id: str) -> dict:
    row = collection("schedule_recording_batches").get(batch_id)
    if row is None:
        raise KeyError(batch_id)
    return row


def get_batch(batch_id: str) -> RecordingBatch:
    row = _batch_row(batch_id)
    items = []
    updated_at = row["updated_at"]
    for item in row["items"]:
        episode = workflows._rows().get(item.get("workflow_id")) if item.get("workflow_id") else None
        if episode:
            updated_at = max(updated_at, episode.get("updated_at") or "")
        items.append(RecordingMember(
            **{**item, "record_at": episode.get("record_at") or row["record_at"], "status": episode["record_state"],
               "next_check_at": episode.get("record_retry_at"),
               "reason": REASONS.get(episode.get("record_wait_code")) or episode.get("error") or item["reason"]}
            if episode and episode.get("state") != "cancelled" else
            {**item, "record_at": row["record_at"], "status": "cancelled" if episode else item["status"]}
        ))
    states = {item.status for item in items}
    state = "scheduled"
    if states & {"dispatching", "recording"}:
        state = "recording"
    elif states <= {"done", "excluded", "cancelled"}:
        state = "completed" if "done" in states else "cancelled"
    elif states & {"failed", "interrupted", "attention"}:
        state = "attention"
    if row.get("overnight"):
        row = {**row, "recovery_until": row.get("recovery_until", DEFAULT_RECOVERY_UNTIL)}
    return RecordingBatch(**{**row, "items": items, "state": state, "updated_at": updated_at})


async def _materialize(row: dict, producer) -> None:
    changed = False
    for index, item in enumerate(row["items"]):
        if item["status"] != "pending":
            continue
        attached = workflows._rows().first({"recording_batch_id": row["batch_id"], "recording_order": index})
        if attached:
            item.update(workflow_id=attached["workflow_id"], status="scheduled")
            changed = True
            continue
        motion_revision = item.get("motion_revision")
        if motion_revision:
            try:
                motion_row = nodemotion.require_revision(item["video_id"], motion_revision)
            except ValueError as exc:
                item.update(status="excluded", reason=str(exc))
                changed = True
                continue
        video = get_video(item["video_id"]) if not motion_revision else None
        if not motion_revision and (video is None or not video.ready or recording_revision(video) != item["revision"]):
            item.update(status="excluded", reason="La revisión aprobada del video cambió.")
            changed = True
            continue
        related = next((old for old in workflows.list_workflows()
                        if old.get("dispatch_version") == 2 and old.get("video_id") == item["video_id"] and old.get("state") == "ready"
                        and old.get("record_state") == "none"), None)
        metadata = {"recording_batch_id": row["batch_id"], "recording_order": index,
                    "recording_revision": item["revision"]}
        if row.get("overnight"):
            metadata.update(overnight=True, timezone=row["timezone"], recovery_until=row.get("recovery_until", DEFAULT_RECOVERY_UNTIL))
        if motion_revision:
            metadata.update(motion_draft_id=item["video_id"], motion_revision=motion_revision,
                            motion_demo=bool(motion_row.get("original")))
        if item.get("thumbnail_snapshot"):
            metadata["thumbnail_snapshot"] = item["thumbnail_snapshot"]
        if item.get("reusable_job_id"):
            metadata.update(reuse_recording_id=item["reusable_job_id"])
        if related:
            episode = await workflows._update(related["workflow_id"], **metadata, state="scheduled",
                record_state="scheduled", record_at=row["record_at"], formats=row["formats"])
        else:
            productions = collection("explainer_productions")
            production = productions.first({"video_id": item["video_id"], "mcp_creation_complete": True}) or productions.first({
                "video_id": item["video_id"], "origin": "agente"})
            direct_episode_id = hashlib.sha256(f"editorial:{production['production_id']}".encode()).hexdigest()[:20] if production else None
            if direct_episode_id and workflows._rows().get(direct_episode_id):
                direct_episode_id = None
            episode = await workflows.create_workflow(workflows.WorkflowRequest(
                request_id=f"recording:{row['batch_id']}:{item['candidate_id']}", video_id=item["video_id"],
                record_at=row["record_at"], timezone=row["timezone"], formats=row["formats"],
            ), producer, origin="mcp" if production else row["origin"], actor=row.get("actor"),
                metadata=metadata, episode_id=direct_episode_id)
        item.update(workflow_id=episode["workflow_id"], status="scheduled")
        changed = True
    if changed:
        await collection("schedule_recording_batches").update(row["batch_id"], {
            "items": row["items"], "updated_at": datetime.now(timezone.utc).isoformat(),
        })


async def reconcile_batches(producer) -> None:
    async with named_lock("workflow-dispatch"):
        for row in collection("schedule_recording_batches").list():
            if any(item["status"] == "pending" for item in row["items"]):
                await _materialize(row, producer)


async def create_batch(body: RecordingRequest, recorder, producer, *, origin: str, actor: str | None) -> RecordingBatch:
    if not body.request_id:
        raise ValueError("request_id es obligatorio")
    batch_id = hashlib.sha256(f"recording-batch:{body.request_id}".encode()).hexdigest()[:20]
    omit = {"recovery_until"} if "recovery_until" not in body.model_fields_set else set()
    if not body.overnight:
        omit.add("overnight")
    payload = body.model_dump(exclude=omit)
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    async with named_lock("workflow-dispatch"):
        batches = collection("schedule_recording_batches")
        row = batches.get(batch_id)
        if row is not None:
            if row["request_hash"] != fingerprint:
                raise ValueError("request_id ya pertenece a otro lote")
        else:
            preview = preview_recording(body, recorder)
            if not preview.eligible_count:
                raise ValueError("El lote no contiene videos disponibles para grabar")
            items = []
            for candidate in preview.items:
                motion_revision = candidate.motion_revision if candidate.eligible else None
                video = get_video(candidate.video_id) if candidate.eligible and not motion_revision else None
                if candidate.eligible and body.overnight and not _supports_overnight(video):
                    raise ValueError(f"No se verificó HyperFrames nocturno para {candidate.title}")
                from src.core.explainer.static_thumbnails import recording_snapshot

                snapshot = recording_snapshot(video) if video else None
                items.append({
                    "candidate_id": candidate.candidate_id, "video_id": candidate.video_id,
                    "status": "pending" if video or motion_revision else "excluded", "reason": candidate.reason,
                    "motion_revision": motion_revision,
                    "reusable_job_id": None if snapshot else candidate.reusable_job_id,
                    "revision": recording_revision(video) if video else None,
                    "thumbnail_snapshot": snapshot,
                })
            now = datetime.now(timezone.utc).isoformat()
            row = {**payload, "batch_id": batch_id, "request_hash": fingerprint,
                   "items": items, "origin": origin, "actor": actor, "created_at": now, "updated_at": now}
            await batches.insert(row)
        await _materialize(row, producer)
        from src.schedule.application.inventory import invalidate_recordings

        invalidate_recordings()
        return get_batch(batch_id)
