"""Explicit, persistent preparation, recording and publication requests.

Preparation and uploads use the existing batch and publication services. A
workflow records only the user's stage deadlines and their durable dispatch
references; it never chooses a channel or retries an ambiguous side effect.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

import structlog
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core.data import collection
from src.core.explainer.batches import PreparationItem, scheduled_time, submit_batch
from src.core.explainer.catalog import get_video
from src.core.explainer.runtime import named_lock
from src.core.schedule import night_recording
from src.core.schedule import queue_repository
from src.core.task_ownership import task_is_owned
from src.schedule.adapters.agents import start_editorial_workflow
from src.schedule.adapters.storage import EPISODES, LEGACY_WORKFLOWS, episodes
from src.schedule.execution import IMAGE_DESIGNS

logger = structlog.get_logger(__name__)
_publish_tasks: dict[str, asyncio.Task] = {}


class WorkflowTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform: Literal["youtube", "facebook", "instagram", "tiktok"]
    account_alias: str = Field(min_length=1, max_length=200)
    format: Literal["16x9", "9x16"] = "9x16"
    privacy: Literal["private", "unlisted", "public"] | None = None

    @model_validator(mode="after")
    def validate_privacy(self):
        if self.privacy is not None and self.platform != "youtube":
            raise ValueError("La privacidad por cuenta solo está disponible para YouTube")
        return self


class WorkflowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=1, max_length=200)
    video_id: str | None = None
    preparation: PreparationItem | None = None
    prepare_at: str | None = None
    record_at: str | None = None
    publish_at: str | None = None
    timezone: str = "America/La_Paz"
    formats: list[Literal["16x9", "9x16"]] = Field(default_factory=lambda: ["9x16"], min_length=1)
    targets: list[WorkflowTarget] = Field(default_factory=list, max_length=50)
    privacy: Literal["private", "unlisted", "public"] = "private"
    grace_minutes: int | None = Field(default=None, ge=0, le=10080)
    editorial_mode: Literal["legacy", "mcp_cli"] = "legacy"
    agent_model: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}$")
    reasoning_effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None
    generate_images: bool = False
    editions: Literal["all_supported"] | None = None

    @model_validator(mode="after")
    def validate_stages(self):
        if bool(self.video_id) == bool(self.preparation):
            raise ValueError("Elige un video existente o los datos de uno nuevo")
        if self.editions:
            from src.config.settings import BASE_DIR
            from src.core.agente.unified_catalog import video_languages

            if (self.editorial_mode != "mcp_cli" or self.preparation is None
                    or not video_languages(self.preparation.design, BASE_DIR / "src/templates")["editions"]):
                raise ValueError("Todas las ediciones requieren un diseño compatible y preparación por MCP.")
        if self.editorial_mode == "mcp_cli":
            if self.preparation is None:
                raise ValueError("MCP preparation requires a new video brief.")
            if self.preparation.agent not in {None, "codex", "claude"}:
                raise ValueError("Choose Codex or Claude for MCP preparation.")
            if self.generate_images and (self.preparation.agent == "claude" or self.preparation.design not in IMAGE_DESIGNS):
                raise ValueError("Las imágenes generadas requieren Codex y una plantilla compatible.")
        elif self.agent_model or self.reasoning_effort or self.generate_images:
            raise ValueError("CLI options require MCP preparation.")
        try:
            ZoneInfo(self.timezone)
        except (KeyError, ValueError) as exc:
            raise ValueError("Zona horaria desconocida") from exc
        for field in ("prepare_at", "record_at", "publish_at"):
            value = getattr(self, field)
            if value:
                setattr(self, field, scheduled_time(value, self.timezone).isoformat())
        if not self.preparation and self.prepare_at:
            raise ValueError("Un video existente no necesita preparación")
        if self.publish_at and not self.record_at:
            raise ValueError("Indica también cuándo grabar antes de publicar")
        if not self.preparation and not self.record_at:
            raise ValueError("Indica cuándo grabar el video")
        if self.prepare_at and self.record_at and self.record_at < self.prepare_at:
            raise ValueError("La grabación debe ser posterior a la preparación")
        if self.publish_at and self.record_at and self.publish_at <= self.record_at:
            raise ValueError("La publicación debe ser posterior a la grabación")
        if any(t.format not in self.formats for t in self.targets):
            raise ValueError("El formato de cada canal debe estar incluido en la grabación")
        if len({(t.platform, t.account_alias, t.format) for t in self.targets}) != len(self.targets):
            raise ValueError("No repitas un canal con el mismo formato")
        return self


class WorkflowPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    targets: list[WorkflowTarget] | None = Field(default=None, max_length=50)
    record_at: str | None = None
    publish_at: str | None = None
    privacy: Literal["private", "unlisted", "public"] | None = None
    grace_minutes: int | None = Field(default=None, ge=0, le=10080)
    cancel: bool = False
    resume: bool = False
    expected_version: int | None = Field(default=None, ge=1)


def _rows():
    return episodes


def list_workflows() -> list[dict]:
    return sorted(_rows().list(), key=lambda r: r.get("created_at", ""), reverse=True)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _update(key: str, **patch) -> dict:
    current = _rows().get(key)
    if current and all(current.get(k) == v for k, v in patch.items()):
        return current
    if current is None:
        raise KeyError(key)
    return await _rows().update(key, {**patch, "version": current.get("version", 1) + 1, "updated_at": _now()})


async def create_workflow(body: WorkflowRequest, producer, *, origin: str = "web",
                          actor: str | None = None, metadata: dict | None = None,
                          episode_id: str | None = None, editorial_production: dict | None = None) -> dict:
    cli_fields = {"editorial_mode", "agent_model", "reasoning_effort", "generate_images"}
    payload = body.model_dump(exclude=cli_fields if body.editorial_mode == "legacy" else None)
    if payload.get("editions") is None:
        payload.pop("editions", None)
    if payload.get("grace_minutes") is None:
        payload.pop("grace_minutes", None)
    for target in payload["targets"]:
        if target.get("privacy") is None:
            target.pop("privacy", None)
    fingerprint = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    key = episode_id or hashlib.sha256(body.request_id.encode()).hexdigest()[:20]
    async with named_lock("workflow-admission"):
        old = _rows().get(key)
        if old:
            if old.get("request_hash") != fingerprint:
                raise ValueError("request_id ya pertenece a otro pedido")
            old = await _attach_editions(old)
            return await _ensure_preparation(old, producer) if old.get("preparation") and not old.get("production_id") else old
        if (metadata or {}).get("motion_draft_id"):
            from src.schedule.adapters import nodemotion

            motion = nodemotion.require_revision(body.video_id, metadata["motion_revision"])
            title, category, design = (motion.get("name") or motion["template_id"],
                                       nodemotion.draft_category(motion), motion["template_id"])
        elif body.video_id:
            video = get_video(body.video_id)
            if video is None or not video.ready:
                raise ValueError("El video no existe o todavía no está listo para grabar")
            title, category, design = video.title, video.category_path, video.design
        else:
            title, category, design = body.preparation.topic, body.preparation.category_path, body.preparation.design
        row = {**payload, **(metadata or {}), "workflow_id": key, "request_hash": fingerprint,
               "origin": origin, "actor": actor, "version": 1, "dispatch_version": 2,
               "topic": title, "category_path": category, "design": design,
               "production_id": None, "batch_id": None, "record_job_id": None,
               "scheduled_job_id": None, "queue_entry_ids": [],
               "state": "scheduled", "record_state": "scheduled" if body.record_at else "none",
               "publish_state": ("pending_channels" if not body.targets else "waiting_render") if body.publish_at else "none",
               "error": None, "created_at": _now(), "updated_at": _now()}
        if editorial_production:
            production_id = editorial_production["production_id"]
            row.update(production_id=production_id, editorial_production_id=production_id,
                       video_id=editorial_production["video_id"])
        # Persist before batch admission. An interrupted POST can safely re-use
        # its batch request ID without creating a second production.
        await _rows().insert(row)
        try:
            return await _ensure_preparation(await _attach_editions(row), producer)
        except BaseException:
            await _update(key, state="attention", error="No se pudo registrar la preparación; reintenta con el mismo pedido")
            raise


async def _attach_editions(row: dict) -> dict:
    if not row.get("editions") or row.get("edition_batch_id"):
        return row
    from src.editorial import edition_batches, requests
    from src.schedule.adapters.agents import _options

    provider, model, effort = _options(row)
    agent = requests.AgentOptions(provider=provider, model=model, effort=effort or "high")
    batch = await edition_batches.create(None, row.get("video_id"), row["actor"], agent,
                                         production_id=row.get("editorial_production_id"),
                                         workflow_id=row["workflow_id"])
    return await _update(row["workflow_id"], edition_batch_id=batch["id"])


async def _ensure_preparation(row: dict, producer) -> dict:
    if row.get("editorial_mode") == "mcp_cli":
        return row
    if row.get("preparation") and not row.get("production_id"):
        batch = await submit_batch(producer, [PreparationItem.model_validate(row["preparation"])],
            at=row.get("prepare_at") or row["created_at"], zone=row["timezone"],
            label="Programación desde la web", request_id=f"workflow:{row['workflow_id']}")
        production = batch["productions"][0]
        return await _update(row["workflow_id"], batch_id=batch["batch_id"],
            production_id=production["production_id"], video_id=production["video_id"], error=None,
            prepare_at=batch["scheduled_at"], state="scheduled")
    return row


def preview_workflow_update(key: str, body: WorkflowPatch) -> tuple[dict, dict]:
    row = _rows().get(key)
    if row is None:
        raise KeyError(key)
    if body.expected_version is not None and row.get("version", 1) != body.expected_version:
        raise ValueError("La programación cambió. Vuelve a consultar el episodio")
    if row["state"] == "cancelled":
        raise ValueError("El pedido ya está cancelado")
    if body.resume:
        if body.model_fields_set - {"resume", "expected_version"}:
            raise ValueError("Solicita el reintento editorial por separado")
        if row.get("state") != "attention" or row.get("resume_supported") is not True:
            raise ValueError("Esta etapa no admite reintento desde Programación")
        return row, {"state": "scheduled", "editorial_state": "executor_waiting", "resume_supported": False,
                     "executor_task_id": None, "executor_stage": None, "error": None,
                     "executor_feedback_stage": None, "executor_feedback": None,
                     "editorial_retry_requested": row.get("resume_background") is True, "resume_background": False,
                     "executor_generation": row.get("executor_generation", 0) + 1}
    entries = [queue_repository.get(i) for i in row.get("queue_entry_ids", [])]
    if body.cancel:
        if row.get("editorial_mode") == "mcp_cli" and task_is_owned("schedule-editorial", key):
            raise ValueError("The current editorial stage is running.")
        if row["record_state"] in {"dispatching", "recording"} or any(
            e and e.status.value in {"publishing", "published", "outcome_unknown"} for e in entries):
            raise ValueError("No se puede cancelar una etapa ya iniciada")
        if row.get("production_id"):
            production = collection("explainer_productions").get(row["production_id"])
            if production and production.get("state") not in {"ready", "done", "failed", "incomplete", "queued"}:
                raise ValueError("La preparación ya está en ejecución")
        return row, {"state": "cancelled"}
    if any(e and e.status.value != "cancelled" for e in entries):
        raise ValueError("La publicación ya está en cola; cancela el pedido antes de reemplazarlo")
    if body.record_at and row["record_state"] not in {"scheduled", "waiting_preparation", "none"}:
        raise ValueError("La grabación ya ha empezado")
    if row.get("dispatch_version") != 2 and (body.grace_minutes is not None or any(
            target.privacy is not None for target in body.targets or [])):
        raise ValueError("Usa un episodio nuevo para elegir privacidad por destino o un margen de publicación.")
    patch = body.model_dump(exclude_none=True, exclude={"cancel", "resume", "expected_version"})
    if row.get("publication_only"):
        if set(patch) - {"publish_at"}:
            raise ValueError("Solo se puede cambiar la fecha de esta publicación antes de entrar en cola")
        if "publish_at" in patch:
            patch["publish_at"] = scheduled_time(patch["publish_at"], row["timezone"]).isoformat()
        return row, patch
    candidate = {k: row[k] for k in WorkflowRequest.model_fields if k in row}
    if row.get("preparation"):
        candidate["video_id"] = None
    candidate.update(patch)
    validated = WorkflowRequest.model_validate(candidate)
    for field in ("record_at", "publish_at"):
        if field in patch:
            patch[field] = getattr(validated, field)
    if body.record_at and row["record_state"] == "none":
        patch["record_state"] = "scheduled"
    patch["publish_state"] = ("pending_channels" if not validated.targets else "waiting_render") if validated.publish_at else "none"
    patch["state"] = "scheduled" if row["record_state"] != "done" else ("pending_channels" if not validated.targets else "rendered")
    return row, patch


async def update_workflow(key: str, body: WorkflowPatch, *, authorize: Callable[[dict], None] | None = None) -> dict:
    async with named_lock("workflow-dispatch"):
        row, patch = preview_workflow_update(key, body)
        if authorize is not None:
            authorize(row)
        if body.cancel:
            if row.get("production_id"):
                production = collection("explainer_productions").get(row["production_id"])
                if production and production.get("state") == "queued":
                    await collection("explainer_productions").update(row["production_id"], {"state": "failed", "error": "Programación cancelada por el usuario"})
            for entry_id in row.get("queue_entry_ids", []):
                entry = queue_repository.get(entry_id)
                if entry and entry.status.value == "queued":
                    await queue_repository.cancel(entry.entry_id)
        return await _update(key, **patch)


def _due(value: str | None, now: datetime) -> bool:
    return bool(value) and scheduled_time(value) <= now


async def process_workflows(producer, recorder, now: datetime | None = None, publisher_getter=None,
                            *, legacy: bool | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    async with named_lock("workflow-dispatch"):
        rows = list_workflows() if legacy is None else collection(LEGACY_WORKFLOWS if legacy else EPISODES).list()
        pending = sorted(rows, key=lambda row: (
            row.get("record_at") or row.get("created_at", ""), row.get("record_initial_at") or "",
            row.get("recording_batch_id") or "",
            row.get("recording_order", 0)))
        for initial in pending:
            if initial["state"] in {"cancelled", "done", "attention"}:
                if initial["state"] == "cancelled" and initial.get("executor_task_id"):
                    start_editorial_workflow(initial)
                continue
            try:
                row = await _ensure_preparation(initial, producer)
                if row.get("editorial_mode") == "mcp_cli" and row.get("editorial_state") != "ready":
                    if _due(row.get("prepare_at") or row.get("created_at"), now):
                        start_editorial_workflow(row)
                    continue
                await _process_one(row, recorder, now, publisher_getter)
            except Exception as exc:
                logger.warning("schedule_workflow_failed", workflow_id=initial["workflow_id"], error_type=type(exc).__name__)
                await _update(initial["workflow_id"], state="attention", error=str(exc)[:1500])


async def _process_motion_recording(row: dict, now: datetime) -> dict:
    from src.schedule.adapters import nodemotion
    from src.core.task_ownership import task_is_owned

    key = row["workflow_id"]
    draft_id = row["motion_draft_id"]
    state = row["record_state"]
    if state in {"scheduled", "waiting_preparation"} and _due(row.get("record_at"), now):
        from src.core import drafts

        draft_job = drafts.load_job(draft_id)
        if draft_job is None:
            raise ValueError("El proyecto de NodeMotion ya no tiene vista previa")
        # Save identity before dispatch so a restart cannot start a duplicate.
        row = await _update(key, record_state="dispatching", state="recording",
                            record_job_id=draft_job.job_id, record_started_at=_now())
        try:
            job_id = await nodemotion.start_recording(draft_id, row["motion_revision"], row["formats"])
        except (ValueError, OSError) as exc:
            return await _update(key, record_state="failed", state="attention", error=str(exc)[:1500])
        return await _update(key, record_state="recording", record_job_id=job_id)
    if state not in {"dispatching", "recording"}:
        return row
    job = collection("jobs").get(row.get("record_job_id")) or {}
    stage = job.get("stage")
    if stage in {"packaged", "published"}:
        return await _update(key, record_state="done", state="rendered", scheduled_job_id=job["job_id"],
                             record_finished_at=_now())
    if stage == "failed":
        return await _update(key, record_state="failed", state="attention",
                             error="; ".join(job.get("errors") or []) or "Falló la grabación de NodeMotion")
    if not task_is_owned("schedule-motion-recording", draft_id):
        return await _update(key, record_state="interrupted", state="attention",
                             error="La grabación de NodeMotion se interrumpió. Revisa el proyecto antes de reintentar.")
    return row


async def _process_one(row: dict, recorder, now: datetime, publisher_getter) -> None:
    key = row["workflow_id"]
    if row.get("production_id"):
        production = collection("explainer_productions").get(row["production_id"])
        if not production or production.get("state") in {"failed", "incomplete"}:
            await _update(key, state="attention", error=(production or {}).get("error") or "La preparación necesita revisión")
            return
        if production.get("state") not in {"ready", "done"}:
            await _update(key, state="preparing" if production.get("state") != "queued" else "scheduled",
                          record_state="waiting_preparation" if row.get("record_at") else "none")
            return
        if not row.get("record_at"):
            await _update(key, state="ready")
            return
    overnight = bool(row.get("overnight"))
    zone = row.get("timezone") or "America/La_Paz"
    end = night_recording.window_end(now, zone) if overnight else None
    motion_recording = row.get("motion_draft_id")
    if motion_recording:
        row = await _process_motion_recording(row, now)
    if not motion_recording and row["record_state"] in {"scheduled", "waiting_preparation"}:
        if not _due(row.get("record_at"), now):
            return
        video = get_video(row["video_id"])
        if video is None or not video.ready:
            raise ValueError("El video aún no está listo para grabar")
        reusable = row.get("reuse_recording_id")
        if row.get("recording_batch_id"):
            from src.schedule.application.recordings import _ready_jobs, recording_revision

            if row.get("recording_revision") != recording_revision(video):
                raise ValueError("La revisión aprobada cambió; vuelve a elegir el video")
            if reusable:
                existing = collection("jobs").get(reusable)
                if not existing or _ready_jobs(video, row["formats"], [existing]) != reusable:
                    raise ValueError("El render reutilizable ya no coincide con la revisión seleccionada")
                row = await _update(key, record_state="done", scheduled_job_id=reusable,
                                    record_finished_at=now.isoformat(), state="rendered")
        if not reusable:
            if overnight:
                from src.config.settings import settings

                if settings.effective_recording_target() != "vps":
                    raise ValueError("La franja nocturna requiere el VPS como destino efectivo.")
                if video.design != "cara-a-cara" or row["formats"] != ["9x16"]:
                    raise ValueError("La grabación nocturna de este diseño aún no está verificada.")
                if end is None or (end - now).total_seconds() < 120:
                    await _update(key, record_at=night_recording.next_window(now, zone).isoformat(),
                                  record_initial_at=row.get("record_initial_at") or row["record_at"])
                    return
                if any(j.state.value in {"queued", "rendering"} for j in recorder.list_jobs(active=True)):
                    return
                if row.get("record_retry_at") and not _due(row["record_retry_at"], now):
                    return
                if not await night_recording.vps_ready():
                    await _update(key, record_retry_at=(now + timedelta(minutes=2)).isoformat(),
                                  error=night_recording.VPS_UNAVAILABLE)
                    return
            if any(j.video_id == video.video_id and j.state.value in {"queued", "rendering", "publishing"}
                   for j in recorder.list_jobs(active=True)):
                # Do not create a duplicate beside a manually started recording.
                raise ValueError("Este video ya tiene otra grabación activa")
            row = await _update(key, record_state="dispatching", record_started_at=now.isoformat(), state="recording")
            token = night_recording.deadline.set(end)
            try:
                job = recorder.submit(video, duration="full", publish=False, formats=row["formats"], publication_hold=True)
            finally:
                night_recording.deadline.reset(token)
            row = await _update(key, record_state="recording", record_job_id=job.job_id, error=None,
                                record_retry_at=None)
    if not motion_recording and row["record_state"] in {"dispatching", "recording"}:
        job = recorder.get_job(row.get("record_job_id"))
        if job is None and overnight:
            from src.schedule.application.recordings import _ready_jobs
            video = get_video(row["video_id"])
            existing = _ready_jobs(video, row["formats"], collection("jobs").list()) if video else None
            if existing:
                await _update(key, record_state="done", scheduled_job_id=existing,
                              record_finished_at=now.isoformat(), state="rendered", error=None)
                return
            await _update(key, state="scheduled", record_state="scheduled", record_job_id=None,
                          record_initial_at=row.get("record_initial_at") or row["record_at"],
                          record_at=night_recording.next_window(now, zone).isoformat(),
                          error="El servidor reinició la cola. Se retomará en la próxima franja nocturna.")
            return
        if job is None:
            await _update(key, state="attention", record_state="interrupted",
                error="El servidor se reinició durante la grabación. Revisa Biblioteca antes de programarla otra vez.")
            return
        if (job.state.value == "failed" and overnight
                and (job.error == night_recording.WINDOW_CLOSED or getattr(job, "retry_private_transport", False))):
            await _update(key, state="scheduled", record_state="scheduled", record_job_id=None,
                          record_initial_at=row.get("record_initial_at") or row["record_at"],
                          record_at=night_recording.next_window(now, zone).isoformat(), error=job.error)
            return
        if job.state.value == "failed":
            await _update(key, state="attention", record_state="failed", error=job.error)
            return
        if job.state.value != "done":
            return
        row = await _update(key, record_state="done", scheduled_job_id=job.scheduled_job_id,
                            record_finished_at=_now(), state="rendered")
    if row["record_state"] != "done":
        return
    if not row.get("publish_at"):
        return
    if not row.get("targets"):
        if row["publish_state"] != "pending_channels" or row["state"] != "pending_channels":
            await _update(key, state="pending_channels", publish_state="pending_channels")
        return
    due = _due(row["publish_at"], now)
    owns_delivery = row.get("dispatch_version") == 2
    expiry = None
    if row.get("grace_minutes") is not None:
        expiry = scheduled_time(row["publish_at"]) + timedelta(minutes=row["grace_minutes"])
    ids = row.get("queue_entry_ids") or []
    if not ids:
        if expiry is not None and now > expiry:
            await _update(key, state="attention", publish_state="expired", error="Venció el margen de publicación")
            return
        if owns_delivery and not due:
            await _update(key, state="publication_scheduled", publish_state="scheduled")
            return
        if row.get("publication_only"):
            if not due or publisher_getter is None:
                return
            from src.schedule.application.publications import verify_saved_publication

            verify_saved_publication(row, publisher_getter)
        else:
            video = get_video(row["video_id"])
            if video is None or not video.publish_ready:
                raise ValueError("Completa la revisión editorial y los textos antes de publicar")
        for target in row["targets"]:
            delivery_id = f"workflow:{key}:{target['platform']}:{target['account_alias']}:{target['format']}"
            privacy = target.get("privacy") or row["privacy"]
            if row.get("publication_only") and target["platform"] != "youtube":
                privacy = None
            entry = await queue_repository.create(
                job_id=row["scheduled_job_id"], platform=target["platform"], account_alias=target["account_alias"],
                format=target["format"], scheduled_at=None if owns_delivery else row["publish_at"],
                privacy=privacy, delivery_id=delivery_id,
                expires_at=expiry.isoformat() if expiry else None,
            )
            ids.append(entry.entry_id)
        row = await _update(key, queue_entry_ids=ids, state="publication_scheduled", publish_state="scheduled")
    if due:
        if publisher_getter is None:
            return
        # The shared queue owns each claim, including calls from a simultaneous
        # recurring scheduler. No workflow retry re-sends failed/unknown uploads.
        from src.core.schedule.engine import publish_entry
        facade = None
        for entry_id in ids:
            entry = queue_repository.get(entry_id)
            if entry and entry.status.value == "queued" and entry_id not in _publish_tasks:
                facade = facade or publisher_getter()
                task = asyncio.create_task(publish_entry(facade, entry))
                _publish_tasks[entry_id] = task
                task.add_done_callback(lambda _, eid=entry_id: _publish_tasks.pop(eid, None))
        entries = [queue_repository.get(i) for i in ids]
        states = {e.status.value for e in entries if e}
        if states == {"published"}:
            await _update(key, state="done", publish_state="published")
        elif states & {"failed", "outcome_unknown", "cancelled"}:
            await _update(key, state="attention", publish_state="failed",
                          error="; ".join(e.error for e in entries if e and e.error) or "Revisa la cola de publicación")
        elif "publishing" in states:
            await _update(key, state="publishing", publish_state="publishing")
