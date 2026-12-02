"""API interna del editor de publicaciones de imagen."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from src.adapters.data.publication_factory import get_publication_components
from src.adapters.data.licensed_reel_music import LicensedReelMusic
from src.core.image_posts.models import PublicationRecord
from src.core.image_posts.deletion import ImagePostDeletionService
from src.core.image_posts.service import ImagePostError, ImagePostService
from src.presentation.api.schemas.image_posts_schema import (
    CreateDeliveriesRequest, ImagePostDeletionRequest, ImagePostPatchRequest, ImageFormatExportRequest, PlanCreateRequest,
    PlanUpdateRequest, ReconcileRequest, RenderRequest, ReviewRequest,
)
from src.presentation.api.image_post_access import (
    ImageSession, require_account_access, require_category_access, require_image_session, require_publication_access,
)
from src.presentation.api.security import require_internal

router = APIRouter(
    prefix="/image-posts", tags=["image-posts"],
    dependencies=[Depends(require_internal), Depends(require_image_session)],
)
_publish_tasks: set[asyncio.Task] = set()


def get_image_post_service() -> ImagePostService:
    return get_publication_components().service


@router.get("/music")
async def list_licensed_music() -> dict[str, Any]:
    """Solo expone pistas locales cuya licencia y hash fueron verificados."""
    catalog = get_image_post_service().music_catalog or LicensedReelMusic()
    tracks = []
    for row in catalog.list():
        safe = {key: row[key] for key in ("music_asset_id", "title", "author", "source_sha256", "license")}
        tracks.append(safe)
    return {"tracks": tracks}


def _raise(exc: Exception) -> None:
    if isinstance(exc, ImagePostError):
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": str(exc)}) from exc
    if isinstance(exc, LookupError):
        raise HTTPException(status_code=403, detail={"code": "ACCOUNT_NOT_LINKED", "message": str(exc)}) from exc
    if isinstance(exc, ValueError):
        message = str(exc)
        code = (
            "REVISION_CONFLICT" if "REVISION_CONFLICT" in message else
            "IDEMPOTENCY_CONFLICT" if "Idempotency-Key" in message else "INVALID_PLAN"
        )
        raise HTTPException(status_code=409 if code in {"REVISION_CONFLICT", "IDEMPOTENCY_CONFLICT"} else 422,
                            detail={"code": code, "message": str(exc)}) from exc
    raise exc


def _record(service: ImagePostService, identifier: str) -> PublicationRecord | None:
    direct = service.get(identifier)
    if direct:
        return direct
    matches = []
    for item in service._all_summaries():
        record = service.get(item["publication_id"])
        if record and (record.post_id == identifier or record.technical.composition_plan.plan_id == identifier):
            matches.append(record)
    return max(matches, key=lambda row: (row.revision, row.created_at)) if matches else None


def _post_json(record: PublicationRecord) -> dict[str, Any]:
    result = record.model_dump(mode="json")
    reel = result.get("technical", {}).get("reel")
    if isinstance(reel, dict):
        reel.pop("storage_key", None)
    variants = result.get("technical", {}).get("format_exports", {})
    slides = [*result.get("technical", {}).get("slides", []),
              *(slide for artwork in variants.values() for slide in artwork.get("slides", [])),
              *(slide for delivery in result.get("deliveries", []) for slide in delivery.get("slides", []))]
    for slide in slides:
        asset_id = slide.get("asset_id")
        slide.pop("storage_key", None)
        slide["preview_url"] = f"/api/v1/image-posts/{record.publication_id}/assets/{asset_id}"
    return result


def _authorize_record(identity: ImageSession, record: PublicationRecord) -> None:
    require_publication_access(identity, record)


def _authorize_delivery(identity: ImageSession, record: PublicationRecord, delivery: Any) -> None:
    require_account_access(
        identity, record.editorial.category_id, delivery.platform, delivery.account_alias
    )


def _account_visible(identity: ImageSession, category_id: str, platform: str, alias: str) -> bool:
    try:
        require_account_access(identity, category_id, platform, alias)
        return True
    except HTTPException as exc:
        if exc.status_code == 403:
            return False
        raise


def _idempotency_key(value: str | None, *, required: bool = False) -> str | None:
    if not value:
        if required:
            raise HTTPException(status_code=400, detail="Idempotency-Key es obligatorio")
        return None
    import uuid
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Idempotency-Key debe ser UUID") from exc


@router.get("/styles")
async def list_styles(category_id: str, identity: ImageSession = Depends(require_image_session)) -> dict[str, Any]:
    try:
        require_category_access(identity, category_id)
        return {"styles": get_image_post_service().get_styles(category_id)}
    except Exception as exc:
        _raise(exc)


@router.get("/designs")
async def list_designs(category_id: str, identity: ImageSession = Depends(require_image_session)) -> dict[str, Any]:
    from src.config.settings import BASE_DIR
    from src.core.image_posts.designs import list_image_designs

    try:
        require_category_access(identity, category_id)
        designs = list_image_designs(BASE_DIR / "src/designs", category_id)
        return {"designs": [design.public_dict() for design in designs]}
    except Exception as exc:
        _raise(exc)


@router.get("/designs/{design_id}/stages/{stage_id}")
async def image_design_stage(
    design_id: str, stage_id: str, identity: ImageSession = Depends(require_image_session)
) -> dict[str, Any]:
    from src.config.settings import BASE_DIR
    from src.core.image_posts.designs import list_image_designs

    design = next((item for item in list_image_designs(BASE_DIR / "src/designs")
                   if item.manifest["id"] == design_id), None)
    if design is None:
        raise HTTPException(status_code=404, detail="Diseño de imagen desconocido")
    require_category_access(identity, design.manifest["category"])
    try:
        stage = design.flow.stage(stage_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Etapa de imagen desconocida") from None
    return {"design_id": design_id, "stage": stage.id, "depends_on": list(stage.depends_on),
            "instructions": design.stage_prompt(stage.id)}


@router.get("/strategies")
async def list_strategies() -> list[dict[str, Any]]:
    from src.core.image_posts import strategies

    return [
        {
            "id": strategy.id,
            "name": strategy.name,
            "description": strategy.description,
            "goal": strategy.goal,
            "template_id": strategy.template_id,
            "facts_needed": strategy.facts_needed,
        }
        for strategy in strategies.list_strategies()
    ]


@router.get("/capabilities")
async def get_capabilities(category_id: str, post_id: str | None = None, identity: ImageSession = Depends(require_image_session)) -> dict[str, Any]:
    try:
        service = get_image_post_service()
        require_category_access(identity, category_id)
        record = _record(service, post_id) if post_id else None
        if post_id and record is None:
            raise HTTPException(status_code=404, detail="Image post not found")
        if record:
            _authorize_record(identity, record)
            if record.editorial.category_id != category_id:
                raise HTTPException(status_code=403, detail="La publicación pertenece a otra categoría")
        result = await service.verified_capabilities(category_id, record)
        result["accounts"] = [
            row for row in result["accounts"]
            if _account_visible(identity, category_id, row["platform"], row["alias"])
        ]
        return result
    except Exception as exc:
        _raise(exc)


@router.post("/plans", status_code=status.HTTP_201_CREATED)
async def create_plan(
    body: PlanCreateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    try:
        require_category_access(identity, body.category_id)
        plan, record = await get_image_post_service().create_plan(
            body.model_dump(exclude_none=True), _idempotency_key(idempotency_key, required=True)
        )
        return {"plan": plan.to_dict(), "post": _post_json(record),
                "validation": {"errors": [], "warnings": []}}
    except Exception as exc:
        _raise(exc)


@router.put("/plans/{plan_id}")
async def update_plan(
    plan_id: str, body: PlanUpdateRequest,
    if_match: str | None = Header(default=None, alias="If-Match"),
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    try:
        service = get_image_post_service()
        existing = _record(service, plan_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Plan not found")
        _authorize_record(identity, existing)
        plan = body.model_dump(mode="json")
        if plan.get("plan_id") != plan_id:
            raise ImagePostError("INVALID_PLAN", "plan_id de la ruta y del cuerpo no coinciden")
        if not if_match:
            raise HTTPException(status_code=428, detail="If-Match es obligatorio")
        try:
            expected_revision = int(if_match.strip('"'))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="If-Match debe contener la revisión") from exc
        record = await service.save_plan(plan, expected_revision)
        return {"plan": record.technical.composition_plan, "post": _post_json(record),
                "validation": {"errors": [], "warnings": []}}
    except Exception as exc:
        _raise(exc)


@router.post("/plans/{plan_id}/render", status_code=status.HTTP_202_ACCEPTED)
async def render_plan(
    plan_id: str, body: RenderRequest,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    try:
        service = get_image_post_service()
        existing = _record(service, plan_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Plan not found")
        _authorize_record(identity, existing)
        record = await service.start_render(plan_id, review_required=body.review_required)
        return {"post_id": record.post_id, "publication_id": record.publication_id,
                "status": record.status.value if hasattr(record.status, "value") else record.status}
    except Exception as exc:
        _raise(exc)


@router.get("")
async def list_image_posts(
    category_id: str | None = None,
    post_status: str | None = Query(default=None, alias="status"),
    limit: int = 24,
    cursor: str | None = None,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    try:
        if category_id:
            require_category_access(identity, category_id)
        elif not identity.is_admin:
            raise HTTPException(status_code=403, detail="Elige una categoría autorizada para ver publicaciones.")
        page = get_image_post_service().list(
            {key: value for key, value in {"category_id": category_id, "status": post_status}.items() if value},
            limit=limit, cursor=cursor,
        )
        items = []
        from src.core.image_posts.artwork import latest_post_revision
        for summary in page.items:
            record = get_image_post_service().get(summary["publication_id"])
            if record:
                if latest_post_revision(get_image_post_service(), record).publication_id != record.publication_id:
                    continue
                try:
                    _authorize_record(identity, record)
                except HTTPException as exc:
                    if exc.status_code != 403:
                        raise
                else:
                    items.append(_post_json(record))
        return {"items": items, "next_cursor": page.next_cursor, "as_of": page.as_of}
    except Exception as exc:
        _raise(exc)


@router.get("/{post_id}/deletion-preview")
async def image_post_deletion_preview(
    post_id: str, identity: ImageSession = Depends(require_image_session)
) -> dict[str, Any]:
    service = get_image_post_service()
    try:
        records = service.repository.records_for_post(post_id)
        if not records:
            raise ImagePostError("IMAGE_POST_NOT_FOUND", "Publicación de imagen no encontrada", 404)
        for record in records:
            _authorize_record(identity, record)
        return ImagePostDeletionService(service).preview(post_id)
    except Exception as exc:
        _raise(exc)


@router.delete("/{post_id}")
async def delete_image_post(
    post_id: str,
    body: ImagePostDeletionRequest,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    service = get_image_post_service()
    try:
        records = service.repository.records_for_post(post_id)
        if not records:
            raise ImagePostError("IMAGE_POST_NOT_FOUND", "Publicación de imagen no encontrada", 404)
        for record in records:
            _authorize_record(identity, record)
        return await ImagePostDeletionService(service).delete(
            post_id, body.confirmation_snapshot
        )
    except Exception as exc:
        _raise(exc)


@router.get("/{post_id}")
async def get_image_post(
    post_id: str, identity: ImageSession = Depends(require_image_session)
) -> dict[str, Any]:
    record = _record(get_image_post_service(), post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    return {**_post_json(record), "trace": get_image_post_service().get_trace(record)}


@router.get("/{post_id}/preview")
async def preview_image_post(
    post_id: str,
    format: str = "9:16",
    slide_id: str | None = None,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    service = get_image_post_service()
    record = _record(service, post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    try:
        from src.core.image_posts.artwork import ImagePostArtwork
        return await ImagePostArtwork(service).preview(record, format, slide_id)
    except Exception as exc:
        _raise(exc)


@router.post("/{post_id}/format")
async def export_image_post_format(
    post_id: str, body: ImageFormatExportRequest, variant: bool = False,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    service = get_image_post_service()
    record = _record(service, post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    try:
        from src.core.image_posts.artwork import ImagePostArtwork
        artwork = ImagePostArtwork(service)
        export = artwork.export_variant if variant else artwork.export
        saved = await export(record, body.revision, body.format)
        return _post_json(saved)
    except Exception as exc:
        _raise(exc)


@router.patch("/{post_id}")
async def patch_image_post(
    post_id: str,
    body: ImagePostPatchRequest,
    if_match: str | None = Header(default=None, alias="If-Match"),
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    service = get_image_post_service()
    record = _record(service, post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    if if_match and if_match.strip('"') not in {str(record.record_version), str(record.revision)}:
        raise HTTPException(status_code=409, detail={"code": "REVISION_CONFLICT"})
    try:
        saved = await service.patch_post(record.publication_id, body.model_dump(exclude_unset=True, mode="json"))
        return _post_json(saved)
    except Exception as exc:
        _raise(exc)


@router.post("/{post_id}/review")
async def review_image_post(
    post_id: str, body: ReviewRequest,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    service = get_image_post_service()
    record = _record(service, post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    try:
        saved = await service.review(record.publication_id, body.revision, body.decision, body.note)
        return _post_json(saved)
    except Exception as exc:
        _raise(exc)


@router.post("/{post_id}/deliveries", status_code=status.HTTP_201_CREATED)
async def create_deliveries(
    post_id: str,
    body: CreateDeliveriesRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    service = get_image_post_service()
    record = _record(service, post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    for target in body.targets:
        require_account_access(
            identity, record.editorial.category_id, target.platform, target.account_alias
        )
    key = _idempotency_key(idempotency_key, required=True)
    try:
        times = [target.scheduled_at for target in body.targets]
        if any(value is None for value in times) and any(value is not None for value in times):
            raise ImagePostError("INVALID_PLAN", "No se mezclan entregas inmediatas y programadas")
        deliveries = await service.schedule_deliveries(
            record.publication_id, body.revision,
            [target.model_dump(mode="json") for target in body.targets],
            body.client_request_id or key, immediate=all(value is None for value in times),
            request_idempotency_key=key,
        )
        return {"deliveries": [delivery.model_dump(mode="json") for delivery in deliveries]}
    except Exception as exc:
        _raise(exc)


def _publish_done(task: asyncio.Task) -> None:
    _publish_tasks.discard(task)
    if not task.cancelled():
        try:
            task.result()
        except Exception:
            pass


@router.post("/deliveries/{delivery_id}/publish-now", status_code=status.HTTP_202_ACCEPTED)
async def publish_delivery_now(
    delivery_id: str,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    from src.core.schedule import engine, queue_repository

    key = _idempotency_key(idempotency_key, required=True)
    service = get_image_post_service()
    record, delivery = service._find_delivery(delivery_id)
    if record is None or delivery is None:
        raise HTTPException(status_code=404, detail="Delivery not found")
    _authorize_delivery(identity, record, delivery)
    request_key = f"publish-now:{delivery_id}:{key}"
    request_hash = hashlib.sha256(
        json.dumps({"delivery_id": delivery_id}, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    try:
        previous = service.repository.get_request(request_key, request_hash)
        if previous:
            return previous["delivery"]
    except Exception as exc:
        _raise(exc)
    try:
        delivery = await service.publish_now(delivery_id)
    except Exception as exc:
        _raise(exc)
    queue_entry = queue_repository.find_for_delivery(delivery_id)
    if queue_entry is None:
        raise HTTPException(status_code=409, detail="Delivery no está en la cola")
    response_data = delivery.model_dump(mode="json")
    try:
        is_first, receipt = service.repository.store_request_once(
            request_key, request_hash, {"delivery": response_data}
        )
    except Exception as exc:
        _raise(exc)
    if is_first:
        task = asyncio.create_task(engine.publish_entry(None, queue_entry))
        _publish_tasks.add(task)
        task.add_done_callback(_publish_done)
    return receipt["delivery"]


@router.post("/deliveries/{delivery_id}/cancel")
async def cancel_delivery(
    delivery_id: str, identity: ImageSession = Depends(require_image_session)
) -> dict[str, Any]:
    try:
        service = get_image_post_service()
        record, existing = service._find_delivery(delivery_id)
        if record is None or existing is None:
            raise HTTPException(status_code=404, detail="Delivery not found")
        _authorize_delivery(identity, record, existing)
        delivery = await service.cancel_delivery(delivery_id)
        return delivery.model_dump(mode="json")
    except Exception as exc:
        _raise(exc)


@router.post("/deliveries/{delivery_id}/reconcile")
async def reconcile_delivery(
    delivery_id: str, body: ReconcileRequest,
    identity: ImageSession = Depends(require_image_session),
) -> dict[str, Any]:
    """Reintento manual de consulta remota, autenticado y sin publicar otra vez."""
    try:
        service = get_image_post_service()
        record, existing = service._find_delivery(delivery_id)
        if record is None or existing is None:
            raise HTTPException(status_code=404, detail="Delivery not found")
        _authorize_delivery(identity, record, existing)
        delivery = await service.reconcile_delivery(
            delivery_id, manual=True, remote_post_id=body.remote_post_id,
        )
        return delivery.model_dump(mode="json")
    except Exception as exc:
        _raise(exc)


@router.get("/deliveries/{delivery_id}")
async def get_delivery(
    delivery_id: str, identity: ImageSession = Depends(require_image_session)
) -> dict[str, Any]:
    record, delivery = get_image_post_service()._find_delivery(delivery_id)
    if delivery is None:
        raise HTTPException(status_code=404, detail="Delivery not found")
    if record is not None:
        _authorize_delivery(identity, record, delivery)
    return delivery.model_dump(mode="json")


@router.get("/{post_id}/assets/{asset_id}")
async def get_preview_asset(
    post_id: str, asset_id: str,
    identity: ImageSession = Depends(require_image_session),
) -> StreamingResponse:
    service = get_image_post_service()
    record = _record(service, post_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Image post not found")
    _authorize_record(identity, record)
    candidates = [*record.technical.slides,
                  *(slide for artwork in record.technical.format_exports.values() for slide in artwork.slides),
                  *(slide for delivery in record.deliveries for slide in delivery.slides)]
    slide = next((item for item in candidates if item.asset_id == asset_id), None)
    if slide is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    try:
        stream = get_publication_components().media.get(slide.storage_key)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail="Asset not found") from exc
    content = stream.read()
    if hashlib.sha256(content).hexdigest() != slide.sha256.lower():
        raise HTTPException(status_code=503, detail="El JPEG archivado cambió desde su aprobación")
    from io import BytesIO
    stream = BytesIO(content)
    return StreamingResponse(stream, media_type="image/jpeg", headers={"ETag": f'"{slide.sha256}"'})
