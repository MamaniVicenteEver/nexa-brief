"""Schedule approved recordings of the same episode for explicit market accounts."""
from pathlib import Path

from src.core import job_tracker, publication_destinations as destinations
from src.core.categories import category_path_for
from src.core.data import collection
from src.core.explainer.catalog import get_video
from src.core.explainer.editions.packaging import approved, resolve_video
from src.core.markets import get_market
from src.core.schedule import queue_repository, video_series


def validate_recording(job: dict):
    if job.get("stage") not in {"packaged", "published"}:
        raise ValueError("La grabación todavía no está lista.")
    locale = get_market(job.get("locale")).locale
    original = get_video(job["video_id"]) if job.get("video_id") else None
    if locale != "es-419" and original is None:
        raise ValueError("No se encontró el original de esta edición.")
    if original is not None:
        if locale != "es-419" and not job.get("revision"):
            raise ValueError("La grabación no tiene una revisión de idioma.")
        edition = resolve_video(original, locale, job.get("revision"))
        if not edition.publish_ready or (edition.edition_path and not approved(edition.edition_path)):
            raise ValueError("La edición requiere aprobación editorial.")
    summary = job_tracker.get_summary(job["job_id"])
    if not summary:
        raise ValueError("La grabación no tiene textos de publicación.")
    if summary.get("locale") and summary["locale"] != locale:
        raise ValueError("Los textos corresponden a otra edición.")
    return locale


def _records(anchor: dict) -> list[dict]:
    return collection("jobs").list({"video_id": anchor["video_id"]}) if anchor.get("video_id") else [anchor]


def _anchor(job_id: str) -> dict:
    record = job_tracker.get(job_id)
    if record is None:
        raise LookupError("Grabación no encontrada.")
    return record


def _category(job: dict) -> str:
    raw = job.get("category") or ""
    return destinations.category_key(category_path_for(raw) or raw)


def candidates(job_id: str, facade) -> dict:
    anchor = _anchor(job_id)
    category = _category(anchor)
    assignments = destinations.options(category, facade.list_accounts())
    recordings = []
    for job in sorted(_records(anchor), key=lambda row: row.get("updated_at", ""), reverse=True):
        try:
            locale = validate_recording(job)
        except ValueError:
            continue
        formats = [fmt for fmt, path in job_tracker.format_paths(job).items()
                   if fmt in {"9x16", "16x9"} and Path(path).is_file()]
        if formats:
            recordings.append({"job_id": job["job_id"], "locale": locale, "formats": formats,
                               "title": job.get("title") or anchor.get("title")})
    declared = {get_market(anchor.get("locale")).locale, *(record["locale"] for record in recordings)}
    if anchor.get("design"):
        from src.config.settings import settings
        from src.core.agente.unified_catalog import video_languages
        config = video_languages(anchor["design"], settings.templates_dir)
        declared.update(row["locale"] for row in config["editions"])
        if config["original"]:
            declared.add(config["original"])
    return {**assignments, "recordings": recordings, "locales": sorted(declared)}


def validate_delivery(job: dict, entry, facade) -> None:
    locale = validate_recording(job)
    selection = destinations.read(_category(job)).get(locale, [])
    if {"platform": entry.platform, "target_id": entry.series_target_id} not in selection:
        raise ValueError("El destino dejó de estar asignado al idioma de esta grabación.")
    account = destinations.account_identity(facade.list_accounts(), entry.platform, entry.series_target_id)
    if not account or account.get("status") != "ok" or account["alias"] != entry.account_alias:
        raise ValueError("La cuenta de publicación cambió. Revisa el destino antes de reintentar.")


async def prepare_plan(anchor_job_id: str, deliveries: list[dict], facade, *, build: bool, owner=None) -> list[dict]:
    anchor = _anchor(anchor_job_id)
    eligible = {job["job_id"]: job for job in _records(anchor)}
    accounts = facade.list_accounts()
    assigned = destinations.read(_category(anchor))
    admitted = []
    identities = set()
    for item in deliveries:
        job = eligible.get(item["job_id"])
        if not job:
            raise ValueError("Cada grabación debe pertenecer al mismo episodio.")
        locale = validate_recording(job)
        if _category(job) != _category(anchor):
            raise ValueError("La grabación pertenece a otra categoría.")
        platform, target_id = item["platform"], item["target_id"]
        if {"platform": platform, "target_id": target_id} not in assigned.get(locale, []):
            raise ValueError(f"La cuenta seleccionada no está asignada a {locale}.")
        account = destinations.account_identity(accounts, platform, target_id)
        if not account or account.get("status") != "ok":
            raise ValueError(f"Reconecta la cuenta de {locale} antes de continuar.")
        key = (locale, platform, target_id, item["format"], item["split"])
        if key in identities:
            raise ValueError("Hay una entrega repetida para el mismo idioma y destino.")
        identities.add(key)
        item = {**item, "account_alias": account["alias"]}
        draft = await (video_series.prepare if build else video_series.preview)(item, facade, owner)
        dates = video_series.dates(draft, item)
        if item["privacy"] not in draft["capabilities"]["privacy"]:
            raise ValueError(f"La cuenta de {locale} no admite la visibilidad elegida.")
        admitted.append({"locale": locale, "draft": draft, "calendar": dates, "settings": {
            k: item[k] for k in ("first", "timezone", "interval_minutes", "overrides", "privacy")
        }})
    return admitted


async def submit_plan(anchor_job_id: str, selections: list[dict], facade, owner=None) -> list:
    # Revalidate the market mapping and use the same media revisions previewed in both clients.
    items = await prepare_plan(anchor_job_id, selections, facade, build=True, owner=owner)
    if any(item["draft"]["state"] != "ready" for item in items):
        raise ValueError("Hay clips en preparación. Espera a que estén listos.")
    plans = []
    for selected, item in zip(selections, items):
        draft, settings = item["draft"], item["settings"]
        if draft["id"] != selected["series_id"]:
            raise ValueError("La grabación o sus cortes cambiaron. Previsualiza de nuevo.")
        dates, token = await video_series.admission(draft, settings, facade)
        plans.append((draft, dates, settings, token))
    return await queue_repository.enqueue_series_batch(plans)
