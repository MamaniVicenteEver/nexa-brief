"""Image agenda and publication scheduling over the shared Schedule transport."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, UUID4

from src.core.categories import _walk, list_categories
from src.core.image_posts.agent_jobs import ImageAgentJobs
from src.core.image_posts.artwork import latest_post_revision, target_artwork
from src.core.image_posts.models import PostStatus
from src.core.image_posts.service import ImagePostError
from src.presentation.api.image_post_access import ImageSession, allowed_categories, require_account_access, require_category_access, require_publication_access
from src.presentation.api.routers import agent_image_catalog, image_posts
from src.presentation.api.schemas.image_posts_schema import DeliveryTarget
from src.schedule.application.image_agenda import delivery_row, list_items
from src.schedule.auth import image_identity, require_image_publication
from src.schedule.image_series_api import image_series_router

router = APIRouter(prefix="/image-posts")
router.include_router(image_series_router(image_identity))


class ScheduledTarget(DeliveryTarget):
    scheduled_at: AwareDatetime
    timezone: str = "America/La_Paz"


class ScheduleImageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID4
    revision: int = Field(ge=1)
    targets: list[ScheduledTarget] = Field(min_length=1, max_length=4)


class ImageRenderTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=128)
    publication_id: str | None = Field(default=None, max_length=128)
    revision: int | None = Field(default=None, ge=1)


class ImageRenderBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[ImageRenderTarget] = Field(min_length=1, max_length=8)


@router.get("/categories")
def image_categories(identity: Annotated[ImageSession, Depends(image_identity)]) -> dict:
    granted = allowed_categories(identity)
    categories = []
    for path, category in _walk(list_categories()):
        category_id = path.rsplit("/", 1)[-1]
        if granted is None or category_id in granted:
            categories.append({"id": category_id, "path": path, "name": category.display_name})
    return {"categories": categories}


@router.post("/render-batches", status_code=202)
async def render_images(body: ImageRenderBatch, identity: Annotated[ImageSession, Depends(image_identity)]) -> dict:
    from src.core.explainer.runtime import named_lock

    service = image_posts.get_image_post_service()
    jobs = ImageAgentJobs()
    eligible = []
    results = []
    for item in body.items:
        if item.publication_id:
            record = service.get(item.publication_id)
            if record is None or item.id not in {record.post_id, record.editorial.source_id}:
                raise HTTPException(404, "Publicación no encontrada.")
            require_publication_access(identity, record)
        else:
            job = jobs.get(item.id)
            if job is None:
                raise HTTPException(404, "Encargo de imagen no encontrado.")
            require_category_access(identity, job["category_id"])
        eligible.append(item)

    for item in eligible:
        try:
            if item.publication_id:
                async with named_lock("schedule-image-admission-" + item.publication_id):
                    record = service.get(item.publication_id)
                    if record is None or record.revision != item.revision or (
                        latest_post_revision(service, record).publication_id != record.publication_id
                    ):
                        raise HTTPException(409, "La revisión cambió.")
                    require_publication_access(identity, record)
                    if record.status not in {PostStatus.DRAFT, PostStatus.RENDERING, PostStatus.READY_FOR_REVIEW}:
                        raise HTTPException(409, "El post no está listo para renderizar.")
                    result = await service.start_render(record.technical.composition_plan.plan_id, review_required=True)
                    state = result.status.value
            else:
                result = await agent_image_catalog.start_image_job_render(item.id, rerender=False)
                state = result["state"]
        except HTTPException as exc:
            results.append({"id": item.id, "state": "rejected", "code": exc.status_code})
        except Exception as exc:
            try:
                image_posts._raise(exc)
            except HTTPException as error:
                results.append({"id": item.id, "state": "rejected", "code": error.status_code})
            else:
                raise
        else:
            results.append({"id": item.id, "state": state})
    return {"items": results}


@router.get("")
def image_agenda(
    identity: Annotated[ImageSession, Depends(image_identity)],
    category: Annotated[str | None, Query(max_length=100)] = None,
    query: Annotated[str, Query(max_length=200)] = "",
    state: Annotated[str | None, Query(max_length=32)] = None,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
) -> dict:
    if start and end and end <= start:
        raise HTTPException(422, "La fecha final debe ser posterior a la inicial.")
    return list_items(
        image_posts.get_image_post_service(), ImageAgentJobs(), identity, category=category,
        search=query, state=state, start=start, end=end, offset=offset, limit=limit,
    )


@router.get("/items/{item_id}")
def image_agenda_item(item_id: str, identity: Annotated[ImageSession, Depends(image_identity)]) -> dict:
    page = list_items(image_posts.get_image_post_service(), ImageAgentJobs(), identity, item_id=item_id, limit=1)
    if not page["items"]:
        raise HTTPException(404, "Publicación no encontrada.")
    return page["items"][0]


@router.get("/{post_id}/accounts")
async def publication_accounts(
    post_id: str, identity: Annotated[ImageSession, Depends(image_identity)],
) -> dict:
    service = image_posts.get_image_post_service()
    record = service.get(post_id)
    if record is None:
        raise HTTPException(404, "Publicación no encontrada.")
    result = await image_posts.get_capabilities(record.editorial.category_id, post_id, identity)
    artwork_formats = [record.technical.composition_plan.format, *record.technical.format_exports]
    available_by_platform: dict[str, list[str]] = {}
    accounts = []
    for row in result["accounts"]:
        platform = row["platform"]
        if platform not in available_by_platform:
            available = []
            for image_format in dict.fromkeys(artwork_formats):
                if image_format not in row["supported_formats"]:
                    continue
                try:
                    target_artwork(service, record, platform, image_format)
                except ImagePostError:
                    continue
                available.append(image_format)
            available_by_platform[platform] = available
        accounts.append({
            "platform": platform, "alias": row["alias"], "name": row["name"],
            "can_publish": row["can_publish"], "supported_formats": row["supported_formats"],
            "available_formats": available_by_platform[platform],
        })
    return {"accounts": accounts}


@router.post("/{post_id}/deliveries", status_code=201, dependencies=[Depends(require_image_publication)])
async def schedule_image_post(
    post_id: str, body: ScheduleImageRequest, identity: Annotated[ImageSession, Depends(image_identity)],
) -> dict:
    service = image_posts.get_image_post_service()
    record = service.get(post_id)
    if record is None:
        raise HTTPException(404, "Publicación no encontrada.")
    require_publication_access(identity, record)
    for target in body.targets:
        require_account_access(identity, record.editorial.category_id, target.platform, target.account_alias)
    key = str(body.request_id)
    try:
        deliveries = await service.schedule_deliveries(
            record.publication_id, body.revision,
            [target.model_dump(mode="json") for target in body.targets],
            key, request_idempotency_key=key, require_future=True,
        )
    except Exception as exc:
        image_posts._raise(exc)
    return {"deliveries": [delivery_row(delivery) for delivery in deliveries]}


@router.post("/deliveries/{delivery_id}/cancel", dependencies=[Depends(require_image_publication)])
async def cancel_image_delivery(
    delivery_id: str, identity: Annotated[ImageSession, Depends(image_identity)],
) -> dict:
    result = await image_posts.cancel_delivery(delivery_id, identity)
    return {"delivery_id": result["delivery_id"], "status": result["status"]}
