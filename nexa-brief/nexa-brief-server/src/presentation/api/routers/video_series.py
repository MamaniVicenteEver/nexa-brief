"""Publication series routes shared by the authenticated web and MCP."""
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from src.config.exceptions import PublisherError
from src.core.schedule import queue_repository, video_series
from src.presentation.api.schemas.schedule_schema import QueueEntryResponse
from src.presentation.api.schemas.video_series_schema import (
    Identifier, SeriesAdjustment, SeriesDelivery, SeriesDraft, SeriesSchedule,
)
from src.schedule.auth import require_publication


def _actor(request: Request) -> str | None:
    if request.state.schedule_origin == "mcp":
        return request.state.schedule_actor
    return None


def _draft(series_id: str, request: Request) -> dict:
    try:
        draft = video_series.get(series_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    if _actor(request) is not None and draft.get("owner") != _actor(request):
        raise HTTPException(404, "Serie no encontrada.")
    return draft


def _entries(entries) -> list[dict]:
    return [QueueEntryResponse.model_validate(item.model_dump()).model_dump() for item in entries]


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(422, str(exc))
    return HTTPException(422, "La plataforma no confirmó las capacidades de la cuenta. Revisa la conexión.")


def build_router(get_publisher: Callable) -> APIRouter:
    router = APIRouter(prefix="/video-series")

    @router.post("/preview")
    async def preview(body: SeriesDraft, request: Request):
        try:
            return video_series.public(await video_series.preview(body.model_dump(), get_publisher(), _actor(request)))
        except (LookupError, ValueError, PublisherError) as exc:
            raise _error(exc) from exc

    @router.post("", status_code=202)
    async def prepare(body: SeriesDraft, request: Request):
        try:
            return video_series.public(await video_series.prepare(body.model_dump(), get_publisher(), _actor(request)))
        except (LookupError, ValueError, PublisherError) as exc:
            raise _error(exc) from exc

    @router.get("")
    async def list_scheduled(request: Request):
        entries = queue_repository.list_series_entries()
        groups: dict[str, list] = {}
        actor = _actor(request)
        for row in entries:
            groups.setdefault(row.series_id, []).append(row)
        result = []
        for series_id, rows in groups.items():
            try:
                draft = video_series.get(series_id)
            except LookupError:
                continue
            if actor is not None and draft.get("owner") != actor:
                continue
            result.append({**video_series.public(draft), "entries": _entries(sorted(rows, key=lambda e: e.series_part))})
            if len(result) == 100:
                break
        return result

    @router.get("/{series_id}")
    async def status(series_id: Identifier, request: Request):
        draft = _draft(series_id, request)
        return {**video_series.public(draft), "entries": _entries(queue_repository.series_entries(series_id))}

    @router.get("/{series_id}/parts/{part}/media")
    async def part_media(series_id: Identifier, part: int, request: Request):
        draft = _draft(series_id, request)
        try:
            return FileResponse(video_series.media(draft, part), media_type="video/mp4",
                                headers={"Cache-Control": "private, no-store"})
        except (LookupError, ValueError) as exc:
            raise _error(exc) from exc

    @router.post("/{series_id}/calendar/preview")
    async def preview_calendar(series_id: Identifier, body: SeriesSchedule, request: Request):
        draft = _draft(series_id, request)
        try:
            return video_series.dates(draft, body.model_dump())
        except ValueError as exc:
            raise _error(exc) from exc

    @router.post("/{series_id}/deliveries", status_code=202)
    async def submit(series_id: Identifier, body: SeriesDelivery, request: Request):
        require_publication(request)
        draft = _draft(series_id, request)
        try:
            entries = await video_series.submit(draft, body.model_dump(), get_publisher())
        except (LookupError, ValueError, PublisherError) as exc:
            raise _error(exc) from exc
        return _entries(entries)

    @router.patch("/{series_id}/parts/{part}")
    async def adjust(series_id: Identifier, part: int, body: SeriesAdjustment, request: Request):
        require_publication(request)
        draft = _draft(series_id, request)
        try:
            return _entries(await video_series.adjust(draft, part, body.at))
        except (LookupError, ValueError) as exc:
            raise _error(exc) from exc

    @router.post("/{series_id}/parts/{part}/retry")
    async def retry(series_id: Identifier, part: int, request: Request):
        require_publication(request)
        _draft(series_id, request)
        try:
            return _entries([await queue_repository.retry_series_entry(series_id, part)])[0]
        except (LookupError, ValueError) as exc:
            raise _error(exc) from exc

    return router
