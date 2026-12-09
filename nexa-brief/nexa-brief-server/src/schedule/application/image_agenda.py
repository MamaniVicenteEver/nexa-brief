"""Read model for image posts and the MCP jobs that produce them."""

from collections import Counter
from datetime import datetime
from typing import Any

from fastapi import HTTPException

from src.core.image_posts.agent_jobs import ImageAgentJobs, STAGE_MODELS
from src.core.image_posts.models import Delivery, PublicationRecord
from src.core.image_posts.service import ImagePostService
from src.presentation.api.image_post_access import ImageSession, allowed_categories, require_publication_access

POST_STATES = {
    "draft": "ready_render", "rendering": "rendering",
    "rendered": "review", "ready_for_review": "review",
    "approved": "ready", "scheduled": "scheduled",
    "completed": "published", "partial": "attention", "failed": "attention",
    "cancelled": "cancelled", "removed": "cancelled", "removal_pending_manual": "attention",
}


def delivery_row(delivery: Delivery) -> dict[str, Any]:
    return {
        "delivery_id": delivery.delivery_id,
        "platform": delivery.platform,
        "account_alias": delivery.account_alias,
        "status": delivery.status.value,
        "scheduled_at": delivery.scheduled_at,
        "published_at": delivery.published_at,
    }


def _post_row(record: PublicationRecord, job: dict | None, *, detail: bool) -> dict[str, Any]:
    ref = record.editorial.source_id or ""
    from_mcp = bool(job or ref.startswith("ijob_"))
    slides = record.technical.slides
    deliveries = [delivery_row(delivery) for delivery in record.deliveries]
    state = POST_STATES[record.status.value]
    statuses = {delivery["status"] for delivery in deliveries}
    if state == "scheduled" and statuses <= {"cancelled", "draft"}:
        state = "ready"
    if statuses & {"failed_permanent", "failed_retryable", "outcome_unknown"}:
        state = "attention"
    if "publishing" in statuses:
        state = "publishing"
    return {
        "id": ref if from_mcp else record.post_id,
        "post_id": record.post_id,
        "publication_id": record.publication_id,
        "revision": record.revision,
        "title": record.editorial.title or record.editorial.topic or record.post_id,
        "category_id": record.editorial.category_id,
        "kind": record.technical.kind,
        "format": record.technical.composition_plan.format,
        "origin": "mcp" if from_mcp else "web",
        "state": state,
        "stage": record.status.value,
        "created_at": job["created_at"] if job else record.created_at,
        "updated_at": record.updated_at,
        "completed_stages": list(job["outputs"]) if job else [],
        "slide_count": len(slides),
        "cover_asset_id": slides[0].asset_id if slides else None,
        **({"asset_ids": [slide.asset_id for slide in slides]} if detail else {}),
        "deliveries": deliveries,
        "can_schedule": bool(
            slides and record.technical.validations and all(check.passed for check in record.technical.validations)
            and record.status.value in {"approved", "scheduled", "partial"}
            and (not record.editorial.review.required or record.editorial.review.approved_at or record.status.value == "approved")
        ),
    }


def _job_row(job: dict) -> dict[str, Any]:
    return {
        "id": job["job_id"],
        "post_id": None,
        "publication_id": None,
        "revision": None,
        "title": job["topic"],
        "category_id": job["category_id"],
        "kind": job.get("post_type", "image"),
        "format": job["format"],
        "origin": "mcp",
        "state": "ready_render" if set(job["outputs"]) == set(STAGE_MODELS) else "preparing",
        "stage": "agent",
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
        "completed_stages": list(job["outputs"]),
        "slide_count": 0,
        "cover_asset_id": None,
        "deliveries": [],
        "can_schedule": False,
    }


def _instant(value: datetime | str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value


def list_items(
    service: ImagePostService, jobs: ImageAgentJobs, identity: ImageSession, *,
    category: str | None = None, search: str = "", state: str | None = None,
    start: datetime | None = None, end: datetime | None = None,
    offset: int = 0, limit: int = 24, item_id: str | None = None,
) -> dict:
    categories = allowed_categories(identity)
    if category and categories is not None and category not in categories:
        raise HTTPException(403, "No tienes permiso sobre esta categoría.")
    if category:
        categories = {category}
    if categories == set():
        return {"items": [], "total": 0, "counts": {}}

    # Read jobs first. A publication saved before the job link commits still
    # carries its source job ID and replaces its preparation row in this snapshot.
    pending = {job["job_id"]: job for job in jobs.list(categories)}
    latest: dict[str, PublicationRecord] = {}
    for summary in service._all_summaries({"category_id": category} if category else None):
        if categories is not None and summary["category_id"] not in categories:
            continue
        record = service.get(summary["publication_id"])
        if record is None:
            continue
        prev = latest.get(record.post_id)
        if prev is None or (record.revision, record.created_at) > (prev.revision, prev.created_at):
            latest[record.post_id] = record

    rows = []
    for record in latest.values():
        job = pending.pop(record.editorial.source_id or "", None)
        try:
            require_publication_access(identity, record)
        except HTTPException as exc:
            if exc.status_code != 403:
                raise
        else:
            rows.append(_post_row(record, job, detail=item_id is not None))
    rows.extend(_job_row(job) for job in pending.values() if not job.get("publication_id"))

    search = search.strip().casefold()
    matched = []
    counts: Counter = Counter()
    for row in rows:
        if item_id and row["id"] != item_id:
            continue
        if search and not any(search in row[key].casefold() for key in ("title", "category_id", "id")):
            continue
        deliveries = [
            delivery["published_at"] or delivery["scheduled_at"] for delivery in row["deliveries"]
            if delivery["status"] != "cancelled" and (delivery["published_at"] or delivery["scheduled_at"])
        ]
        dates = [_instant(stamp) for stamp in [row["created_at"], row["updated_at"], *deliveries]]
        if not any((start is None or stamp >= start) and (end is None or stamp < end) for stamp in dates):
            continue
        counts[row["state"]] += 1
        if state is None or row["state"] == state:
            matched.append(row)
    matched.sort(key=lambda row: (_instant(row["updated_at"]), row["id"]), reverse=True)
    return {"items": matched[offset:offset + limit], "total": len(matched), "counts": dict(counts)}
