"""Recurring publication of approved images through the existing slot repository."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core.explainer.runtime import named_lock
from src.core.schedule import slot_repository
from src.core.schedule.models import ScheduleSlot
from src.presentation.api.image_post_access import require_account_access
from src.presentation.api.routers import image_posts
from src.schedule.auth import require_image_publication

IMAGE_KINDS = {"image", "carousel"}
IMAGE_PLATFORMS = {"facebook", "instagram"}
Weekday = Annotated[int, Field(ge=0, le=6)]
LocalTime = Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]


class ImageSeriesInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    category_id: str = Field(min_length=1, max_length=100)
    platform: Literal["facebook", "instagram"]
    account_alias: str = Field(min_length=1, max_length=128)
    content_kind: Literal["image", "carousel"]
    days: list[Weekday] = Field(min_length=1, max_length=7)
    times: list[LocalTime] = Field(min_length=1, max_length=4)
    enabled: bool = True
    starts_on: date | None = None
    ends_on: date | None = None

    @model_validator(mode="after")
    def valid_interval(self):
        if self.starts_on and self.ends_on and self.starts_on > self.ends_on:
            raise ValueError("La fecha de fin debe ser igual o posterior al inicio.")
        return self

    def slot_fields(self) -> dict:
        fields = self.model_dump(mode="json")
        fields["days"] = sorted(set(self.days))
        fields["times"] = sorted(set(self.times))
        return fields


class ImageSeriesStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


def image_series_router(identity_dependency) -> APIRouter:
    router = APIRouter()
    identity = Depends(identity_dependency)
    publish_guard = [Depends(require_image_publication)]

    def find_slot(slot_id: str, session) -> ScheduleSlot:
        slot = slot_repository.get(slot_id)
        if not slot or slot.content_kind not in IMAGE_KINDS or not slot.category_id:
            raise HTTPException(404, "Serie de imágenes no encontrada.")
        require_account_access(session, slot.category_id, slot.platform, slot.account_alias)
        return slot

    async def accounts_for(category: str, session) -> list[dict]:
        data = await image_posts.get_capabilities(category, None, session)
        return [
            {key: row[key] for key in ("platform", "alias", "name", "can_publish")}
            for row in data["accounts"] if row["platform"] in IMAGE_PLATFORMS
        ]

    async def validate(body: ImageSeriesInput, session, old: ScheduleSlot | None = None) -> None:
        if old and (old.category_id, old.platform, old.account_alias) == (
            body.category_id, body.platform, body.account_alias,
        ) and not body.enabled:
            return
        accounts = await accounts_for(body.category_id, session)
        if not any(account["can_publish"] and (
            account["platform"], account["alias"],
        ) == (body.platform, body.account_alias) for account in accounts):
            raise HTTPException(422, "La cuenta seleccionada no está conectada para esta categoría.")

    @router.get("/series-accounts")
    async def list_accounts(category_id: str, session=identity) -> dict:
        return {"accounts": await accounts_for(category_id, session)}

    @router.get("/series", response_model=list[ScheduleSlot])
    def list_series(session=identity) -> list[ScheduleSlot]:
        visible = []
        for slot in slot_repository.list_slots():
            if slot.content_kind not in IMAGE_KINDS or not slot.category_id:
                continue
            try:
                require_account_access(session, slot.category_id, slot.platform, slot.account_alias)
            except HTTPException as exc:
                if exc.status_code != 403:
                    raise
            else:
                visible.append(slot)
        return visible

    @router.post("/series", response_model=ScheduleSlot, status_code=201, dependencies=publish_guard)
    async def create_series(body: ImageSeriesInput, session=identity) -> ScheduleSlot:
        await validate(body, session)
        fields = body.slot_fields()
        async with named_lock("image-series-create"):
            for slot in slot_repository.list_slots(platform=body.platform, account_alias=body.account_alias):
                if slot.timezone == "America/La_Paz" and all(getattr(slot, key) == value for key, value in fields.items()):
                    return slot
            return await slot_repository.create(**fields, timezone="America/La_Paz")

    @router.put("/series/{slot_id}", response_model=ScheduleSlot, dependencies=publish_guard)
    async def update_series(slot_id: str, body: ImageSeriesInput, session=identity) -> ScheduleSlot:
        current = find_slot(slot_id, session)
        await validate(body, session, current)
        updated = await slot_repository.update(slot_id, **body.slot_fields())
        if updated is None:
            raise HTTPException(404, "Serie de imágenes no encontrada.")
        return updated

    @router.patch("/series/{slot_id}", response_model=ScheduleSlot, dependencies=publish_guard)
    async def change_series_status(slot_id: str, body: ImageSeriesStatus, session=identity) -> ScheduleSlot:
        current = find_slot(slot_id, session)
        if body.enabled:
            await validate(ImageSeriesInput.model_validate({
                key: getattr(current, key) for key in ImageSeriesInput.model_fields
            }).model_copy(update={"enabled": True}), session)
        updated = await slot_repository.update(slot_id, enabled=body.enabled)
        if updated is None:
            raise HTTPException(404, "Serie de imágenes no encontrada.")
        return updated

    return router
