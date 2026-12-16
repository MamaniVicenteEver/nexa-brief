"""Expose current NodeMotion drafts to Schedule without refreshing Studio state."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from src.config.niche_config import find_niche_by_template_id, get_niche_config, list_all_niches
from src.core.categories import category_for_niche, category_path_for
from src.core.data import collection, documents


VIDEO_CATEGORIES = frozenset({"node_motion/letras", "node_motion/promos"})


@dataclass(frozen=True)
class MotionDraft:
    draft_id: str
    title: str
    category: str
    design: str
    state: str
    revision: str | None
    formats: tuple[str, ...]
    job_id: str | None
    reason: str | None = None
    demo: bool = False


def draft_category(row):
    path = category_path_for(row.get("niche_id") or "")
    return path if path in VIDEO_CATEGORIES else None


def is_motion_job(row):
    return category_path_for(row.get("category") or "") in VIDEO_CATEGORIES


def _revision(row, session):
    return hashlib.sha256(json.dumps({
        "draft": row["draft_id"], "updated_at": row.get("updated_at"),
        "approval": (session or {}).get("reviewed_fingerprint"),
    }, sort_keys=True).encode()).hexdigest()


def _readiness(row, job, session, sessions=None) -> tuple[str, str | None]:
    from src.core import drafts

    if row.get("status") in {"rendering", "queued"}:
        return "in_progress", "El proyecto ya se está grabando."
    if row.get("status") == "rendered":
        return "rendered", "El proyecto ya se grabó."
    if row.get("status") != "prepared" or row.get("errors") or not row.get("preview_url"):
        return "needs_review", "Termina la vista previa y la preparación del proyecto en Studio."
    if row["template_id"].startswith("promo-") and not row.get("original"):
        if not session:
            return "needs_review", "Este promo todavía no tiene una revisión editorial registrada."
        if not session.get("quality", {}).get("passed"):
            return "needs_review", "Este promo tiene comprobaciones pendientes en Studio."
        if (session.get("state") != "ready" or not session.get("revision")
                or session.get("approved_revision") != session["revision"]
                or not session.get("reviewed_fingerprint")):
            return "needs_review", "Falta aprobar la revisión vigente del promo en Studio."
    approval = None

    def approved_once(draft):
        nonlocal approval
        if approval is None:
            from src.core.nodemotion.promo.readiness import approved_for_recording
            approval = (approved_for_recording(draft) if sessions is None else
                        approved_for_recording(draft, raw_draft=row, sessions=sessions))
        return approval

    try:
        draft = drafts.Draft.model_validate(row)
        saved_job = drafts.Job.model_validate(job)
        if drafts.can_render(draft, saved_job, approval_check=approved_once):
            return "ready", None
    except (OSError, ValueError):
        return "needs_review", "Revisa los archivos del proyecto en Studio."
    copies = draft.details.copies if draft.details else {}
    if any(output not in copies or not copies[output].title.strip() or not copies[output].description.strip()
           for output in drafts.DEFAULT_RECORD_OUTPUTS):
        return "needs_review", "Faltan textos para uno o más destinos."
    if draft.template_id.startswith("promo-") and not draft.original:
        if not approved_once(draft):
            return "needs_review", "La aprobación editorial no corresponde a la revisión vigente o no se puede verificar. Revisa el proyecto en Studio."
    manifest = draft.thumbnails
    if manifest is None or manifest.selected not in ("A", "B"):
        return "needs_review", "Selecciona una opción de miniatura en Studio."
    option = manifest.options.get(manifest.selected)
    if option is None or not option.text.strip():
        return "needs_review", "Completa el texto de la miniatura seleccionada en Studio."
    return "needs_review", "Revisa en Studio la vista previa y los archivos del proyecto."


def _current_originals(rows):
    """Choose the same unrecorded original (or latest recorded one) as Studio."""
    originals = sorted(
        (row for row in rows if row.get("original") and not row.get("archived_at")),
        key=lambda row: (row.get("status") != "rendered", row.get("created_at") or "", row["draft_id"]),
        reverse=True,
    )
    selected = {}
    for row in originals:
        selected.setdefault(row["template_id"], row)
    return selected


def _formats(niche):
    return ("16x9", "9x16") if niche.has_reels_format() else ("16x9",)


def _project(row, category, niche, jobs, session=None, sessions=None):
    state, reason = _readiness(row, jobs.get(row["draft_id"]) or {}, session, sessions)
    demo = bool(row.get("original"))
    return MotionDraft(
        row["draft_id"], niche.display_name if demo else row.get("name") or niche.display_name,
        category, row["template_id"], state, _revision(row, session), _formats(niche), row.get("job_id"),
        reason, demo=demo,
    )


def list_drafts():
    sessions = collection("promo_chat_sessions").list()
    current = {s.get("draft_id"): s for s in sessions if s.get("draft_id")}
    superseded = {draft for s in sessions for draft in s.get("draft_history") or []
                  if draft != s.get("draft_id")}
    rows = collection("drafts").list()
    originals = _current_originals(rows)
    demos = [
        (niche, category_for_niche(niche.id)) for niche in list_all_niches()
        if niche.active and niche.template.template_id and niche.pipeline_type == "config_driven_template"
    ]
    demos = [(niche, category) for niche, category in demos if category in VIDEO_CATEGORIES]
    relevant = []
    for row in rows:
        if row.get("original") or row.get("archived_at") or row.get("draft_id") in superseded:
            continue
        category = draft_category(row)
        if not category or not str(row.get("template_id", "")).startswith(("lyrics-", "promo-")):
            continue
        session = current.get(row["draft_id"])
        if session and session.get("archived_at"):
            continue
        relevant.append((row, category, session))
    needs_jobs = any(row.get("status") == "prepared" for row in originals.values()) or any(
        row.get("status") == "prepared" for row, _, _ in relevant
    )
    jobs = documents("draft_jobs").all_documents() if needs_jobs else {}
    for row, category, session in relevant:
        try:
            niche = get_niche_config(row["niche_id"])
        except (KeyError, ValueError):
            continue
        yield _project(row, category, niche, jobs, session, sessions)
    for niche, category in demos:
        template = niche.template.template_id
        if original := originals.get(template):
            yield _project(original, category, niche, jobs, sessions=sessions)
        else:
            yield MotionDraft(f"demo:{template}", niche.display_name, category, template, "needs_review",
                              None, _formats(niche), None, "Prepara el video original de esta plantilla en Studio.", demo=True)


def require_revision(draft_id, revision):
    row = collection("drafts").get(draft_id)
    if not row or row.get("archived_at") or not draft_category(row):
        raise ValueError("El borrador de NodeMotion ya no está disponible")
    session = None
    if row.get("original"):
        template = row["template_id"]
        originals = _current_originals(collection("drafts").list({"template_id": template}))
        if not find_niche_by_template_id(template) or (originals.get(template) or {}).get("draft_id") != draft_id:
            raise ValueError("La demo original cambió; vuelve a elegir el video")
    else:
        session = collection("promo_chat_sessions").first({"draft_id": draft_id})
    if (session and session.get("archived_at")) or _revision(row, session) != revision:
        raise ValueError("La revisión de NodeMotion cambió; vuelve a elegir el proyecto")
    return row


async def start_recording(draft_id, revision, formats):
    from src.core import drafts, draft_recording, job_tracker
    from src.core.task_ownership import start_owned_task, task_is_owned

    row = require_revision(draft_id, revision)
    if task_is_owned("schedule-motion-recording", draft_id):
        raise ValueError("NodeMotion ya está grabando este proyecto")
    draft = drafts.Draft.model_validate(row)
    niche = get_niche_config(draft.niche_id)
    if "9x16" in formats and not niche.has_reels_format():
        raise ValueError("Esta plantilla de NodeMotion no admite grabación en 9:16")
    job = drafts.load_job(draft_id)
    if job is None:
        raise ValueError("El borrador ya no tiene una vista previa vigente")
    options = drafts.RenderOptions(formats=formats)
    job = await draft_recording.admit(draft, job, options, hold=True,
                                     validate=lambda _: require_revision(draft_id, revision))
    task = start_owned_task("schedule-motion-recording", draft_id,
                            lambda: drafts.run_render(draft_id, job, on_stage=job_tracker.update))
    if task is None:
        raise ValueError("NodeMotion ya está grabando este proyecto")
    return job.job_id


def job_index():
    """Join native jobs to their drafts and exclude known demos or old revisions."""
    outdated = set()
    for session in collection("promo_chat_sessions").list():
        current = session.get("draft_id")
        outdated.update(draft for draft in session.get("draft_history") or [] if draft != current)
        if session.get("archived_at"):
            outdated.add(current)
    linked, excluded = {}, set()
    for row in collection("drafts").list():
        job_id = row.get("job_id")
        if not job_id or not draft_category(row):
            continue
        if row.get("original") or row.get("archived_at") or row["draft_id"] in outdated:
            excluded.add(job_id)
        else:
            linked[job_id] = row["draft_id"]
    return linked, excluded
