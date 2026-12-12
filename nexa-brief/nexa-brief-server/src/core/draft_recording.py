"""Shared admission for Studio and scheduled native draft recordings."""
from src.config.niche_config import get_niche_config
from src.core import drafts, job_tracker
from src.core.data import collection, get_data_store
from src.core.nodemotion.lyrics.appearance import prepare_render_appearance


async def admit(draft, job, options, *, hold=False, validate=None):
    async with get_data_store().coordination("draft-recording-" + draft.draft_id):
        current = await drafts.get(draft.draft_id)
        if current is None:
            raise ValueError("El borrador no existe")
        job = drafts.load_job(draft.draft_id) or job
        if validate is not None:
            validate(current)
        if not drafts.can_render(current, job):
            raise ValueError("El borrador ya no está listo para grabar")
        job = drafts.apply_render_options(job, options, current.details)
        job = prepare_render_appearance(job, current.template_id, options.background_opacity)
        if job_tracker.get(job.job_id) is None:
            await job_tracker.create(job, get_niche_config(current.niche_id))
        if hold:
            await collection("jobs").update(job.job_id, {
                "publication_hold": True,
                "publication_hold_reason": "Grabación programada; elige los canales en Programación.",
                "draft_id": current.draft_id,
                "design": current.template_id,
            })
        if await drafts.start_render(current.draft_id, job) is None:
            raise ValueError("La revisión del borrador cambió antes de grabar")
        return job
