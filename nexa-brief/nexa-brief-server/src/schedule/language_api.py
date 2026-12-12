"""Shared calendar endpoints for publication plans with one or more language editions."""
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from src.config.exceptions import PublisherError
from src.core import publication_destinations as destinations
from src.core.schedule import video_series
from src.presentation.api.schemas.schedule_schema import QueueEntryResponse
from src.presentation.api.schemas.video_series_schema import SeriesDelivery
from src.schedule.application import language_publications
from src.schedule.auth import require_publication

Platform = Literal["youtube", "tiktok", "facebook", "instagram"]


class Destination(BaseModel):
    platform: Platform
    target_id: str = Field(min_length=1, max_length=256)


class Assignments(BaseModel):
    assignments: dict[str, list[Destination]] = Field(max_length=30)


class Selection(SeriesDelivery):
    model_config = ConfigDict(extra="forbid")
    job_id: str = Field(min_length=1, max_length=250)
    platform: Platform
    target_id: str = Field(min_length=1, max_length=256)
    format: Literal["9x16", "16x9"]
    first: str = Field(min_length=1, max_length=48)
    split: bool = False
    count: int | None = Field(None, ge=2, le=60)
    target_seconds: int = Field(90, ge=1, le=600)
    boundaries_ms: list[int] | None = Field(None, max_length=59)
    series_id: str | None = Field(None, pattern=r"^[0-9a-f]{40}$")


class Plan(BaseModel):
    job_id: str = Field(min_length=1, max_length=250)
    deliveries: list[Selection] = Field(min_length=1, max_length=32)


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    if isinstance(exc, PublisherError):
        return HTTPException(422, "La plataforma no confirmó la cuenta. Revisa su conexión.")
    return HTTPException(422, str(exc))


def build_router(get_publisher):
    router = APIRouter()

    @router.get("/language-destinations/{category}")
    async def read_destinations(category: str):
        try:
            return destinations.options(category, get_publisher().list_accounts())
        except ValueError as exc:
            raise _error(exc) from exc

    @router.put("/language-destinations/{category}")
    async def set_destinations(category: str, body: Assignments, request: Request):
        if request.state.schedule_origin != "web":
            raise HTTPException(403, "Configura las cuentas desde Canales.")
        try:
            accounts = get_publisher().list_accounts()
            await destinations.save(category, body.model_dump()["assignments"], accounts)
            return destinations.options(category, accounts)
        except ValueError as exc:
            raise _error(exc) from exc

    @router.get("/language-publications/{job_id}")
    async def get_recordings(job_id: str):
        try:
            return language_publications.candidates(job_id, get_publisher())
        except (LookupError, ValueError) as exc:
            raise _error(exc) from exc

    async def preview_plan(body: Plan, request: Request, build: bool):
        owner = request.state.schedule_actor if request.state.schedule_origin == "mcp" else None
        try:
            records = await language_publications.prepare_plan(
                body.job_id, body.model_dump()["deliveries"], get_publisher(), build=build, owner=owner,
            )
        except (LookupError, ValueError, PublisherError) as exc:
            raise _error(exc) from exc
        return [{**row, "draft": video_series.public(row["draft"])} for row in records]

    @router.post("/language-publications/preview")
    async def preview(body: Plan, request: Request):
        return await preview_plan(body, request, False)

    @router.post("/language-publications/prepare", status_code=202)
    async def prepare(body: Plan, request: Request):
        return await preview_plan(body, request, True)

    @router.post("/language-publications", status_code=202)
    async def submit(body: Plan, request: Request):
        require_publication(request)
        owner = request.state.schedule_actor if request.state.schedule_origin == "mcp" else None
        try:
            entries = await language_publications.submit_plan(body.job_id, body.model_dump()["deliveries"], get_publisher(), owner)
        except (LookupError, ValueError, PublisherError) as exc:
            raise _error(exc) from exc
        return [QueueEntryResponse.model_validate(row.model_dump()) for row in entries]

    return router
