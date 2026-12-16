"""Authenticated HTTP contract shared by Schedule web and MCP clients."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from src.core.categories import _walk, get_category, list_categories
from src.core.explainer.batches import PreparationItem
from src.core.explainer.designs import designs_for
from src.schedule.application import agenda, inventory, publications, recordings, series, timeline, workflows
from src.schedule.image_api import router as image_router
from src.schedule.language_api import build_router as language_router
from src.presentation.api.routers.video_series import build_router as video_series_router
from src.core.schedule.concurrent_reads import ConcurrentReads
from src.schedule.auth import require_editorial_operator, require_publication, require_schedule
from src.editorial.executor import editorial_capabilities, executor_path
from src.editorial.capabilities import video_design, video_catalog

if TYPE_CHECKING:
    from src.core.explainer.producer import ExplainerProducer


class RequestPreviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idea: str = Field(min_length=3, max_length=2000)
    category_path: str | None = None
    design: str | None = None
    editorial_mode: Literal["legacy", "mcp_cli"] = "legacy"


class RequestPreview(BaseModel):
    idea: str
    preparation: PreparationItem | None = None
    issues: list[str] = Field(default_factory=list)


class EpisodeAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["cancel"]
    expected_version: int | None = Field(default=None, ge=1)


class EpisodeUpdatePreview(BaseModel):
    episode: agenda.Episode
    changes: dict


def _catalog() -> tuple[list[dict], list[dict]]:
    categories, designs = [], []
    for path, category in _walk(list_categories()):
        if category.engine != "explainer_kit":
            continue
        supported, _ = designs_for(path)
        categories.append({"category_path": path, "display_name": category.display_name,
                           "design_ids": [design.design_id for design in supported]})
        designs.extend({"design_id": design.design_id, "name": design.name, "category_path": path}
                       for design in supported)
    return categories, designs


def _editorial_catalog() -> tuple[list[dict], list[dict]]:
    categories = []
    designs = []
    for category, entries in video_catalog():
        path = category["id"]
        supported = [entry for entry in entries if entry["mcp_cli"]]
        if not supported:
            continue
        categories.append({"category_path": path, "display_name": category["nombre"],
                           "design_ids": [entry["id"] for entry in supported]})
        designs.extend({"category_path": path, "design_id": entry["id"], "name": entry["name"], "languages": entry["languages"]}
                       for entry in supported)
    return categories, designs


def _check_preparation(preparation: PreparationItem, editorial_mode: str = "legacy") -> None:
    if editorial_mode == "mcp_cli":
        design = video_design(preparation.category_path, preparation.design)
        if not design or not design["mcp_cli"]:
            raise ValueError("El diseño no está disponible para la preparación editorial por CLI.")
        return
    category = get_category(preparation.category_path)
    if category is None or category.engine != "explainer_kit":
        raise ValueError("La categoría no admite este tipo de preparación")
    designs, _ = designs_for(preparation.category_path)
    if preparation.design not in {design.design_id for design in designs}:
        raise ValueError("El diseño no está disponible para la categoría")


def _check_publication_scope(request: Request, body, row: dict | None = None) -> None:
    if (getattr(body, "targets", None) or getattr(body, "publish_at", None) or getattr(body, "publish_time", None)
            or (row and (row.get("publish_at") or row.get("targets")))):
        require_publication(request)


def _not_found(exc: KeyError) -> HTTPException:
    return HTTPException(404, detail={"code": "schedule_not_found", "message": "Programación no encontrada"})


def _conflict(exc: ValueError) -> HTTPException:
    return HTTPException(409, detail={"code": "schedule_conflict", "message": str(exc)})


def build_workflow_router(get_producer: Callable[[], ExplainerProducer], get_recorder=None,
                          get_publisher=None) -> APIRouter:
    if get_recorder is None:
        from src.presentation.api.routers.explainer import get_recorder
    if get_publisher is None:
        from src.adapters.publishing.factory import get_publisher_facade as get_publisher
    router = APIRouter(dependencies=[Depends(require_schedule)])
    concurrent_reads = ConcurrentReads()

    def shared_agenda(**kwargs):
        return agenda.list_agenda(recorder=get_recorder(), **kwargs)

    def shared_category_counts():
        return inventory.category_counts(recorder=get_recorder())
    router.include_router(image_router)
    router.include_router(language_router(get_publisher))
    router.include_router(video_series_router(get_publisher))

    @router.get("/workflows")
    async def get_workflows() -> list[dict]:
        return workflows.list_workflows()

    async def admit_workflow(body: workflows.WorkflowRequest, request: Request) -> dict:
        _check_publication_scope(request, body)
        if body.editorial_mode == "mcp_cli":
            if executor_path():
                require_editorial_operator(request)
            if body.generate_images and not (await editorial_capabilities())["image_generation"]["available"]:
                raise ValueError("El ejecutor local de imágenes de Codex no está disponible.")
            _check_preparation(body.preparation, body.editorial_mode)
        return await workflows.create_workflow(body, get_producer(), origin=request.state.schedule_origin,
                                               actor=request.state.schedule_actor)

    async def change_workflow(workflow_id: str, body: workflows.WorkflowPatch, request: Request) -> dict:
        def authorize(row: dict) -> None:
            _check_publication_scope(request, body, row)
            if row.get("editorial_mode") == "mcp_cli" and executor_path():
                require_editorial_operator(request)
        return await workflows.update_workflow(workflow_id, body, authorize=authorize)

    @router.post("/workflows", status_code=201)
    async def post_workflow(body: workflows.WorkflowRequest, request: Request) -> dict:
        try:
            return await admit_workflow(body, request)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.patch("/workflows/{workflow_id}")
    async def patch_workflow(workflow_id: str, body: workflows.WorkflowPatch, request: Request) -> dict:
        try:
            return await change_workflow(workflow_id, body, request)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Programación no encontrada") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.get("/agenda")
    async def list_agenda(query: str | None = None, status: str | None = None, category: str | None = None,
                          from_at: Annotated[AwareDatetime | None, Query(alias="from")] = None,
                          until_at: Annotated[AwareDatetime | None, Query(alias="to")] = None,
                          undated: bool = False, actionable: bool = False, demo: bool | None = None,
                          offset: Annotated[int, Query(ge=0)] = 0,
                          limit: Annotated[int, Query(ge=1, le=200)] = 50) -> agenda.Agenda:
        if from_at and until_at and from_at >= until_at:
            raise HTTPException(422, detail="El inicio del período debe ser anterior al final")
        return await concurrent_reads.run(shared_agenda, query=query, status=status or None,
            category=category or None, from_at=from_at, until_at=until_at, undated=undated, offset=offset, limit=limit,
            actionable=actionable, demo=demo)

    @router.get("/status")
    async def get_operational_status(
        category: Annotated[str | None, Query(max_length=100)] = None,
        from_at: Annotated[AwareDatetime | None, Query(alias="from")] = None,
        until_at: Annotated[AwareDatetime | None, Query(alias="to")] = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> dict:
        from src.core.data import collection
        from src.core.schedule import controlled_recording, operational_status

        try:
            vps = await controlled_recording.worker_health()
            return await asyncio.to_thread(
                lambda: operational_status.report(
                    workflows.list_workflows(), collection("queue_entries").list(), collection("jobs").list(),
                    start=from_at, end=until_at, category=category, limit=limit, vps=vps,
                ),
            )
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc

    @router.get("/category-counts")
    async def category_counts() -> inventory.CategoryCounts:
        return await concurrent_reads.run(shared_category_counts)

    @router.get("/timeline")
    async def read_timeline(
        from_at: Annotated[AwareDatetime, Query(alias="from")],
        until_at: Annotated[AwareDatetime, Query(alias="to")],
        query: str | None = None, category: str | None = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 100,
    ) -> timeline.Timeline:
        if from_at >= until_at:
            raise HTTPException(422, detail="El inicio del período debe ser anterior al final")
        return await concurrent_reads.run(timeline.list_timeline, start=from_at, end=until_at, query=query,
                                       category=category or None, limit=limit)

    @router.get("/episodes/{episode_id}")
    async def read_episode(episode_id: str) -> agenda.Episode:
        try:
            return await asyncio.to_thread(agenda.get_episode, episode_id, recorder=get_recorder())
        except KeyError as exc:
            raise _not_found(exc) from exc

    @router.post("/episodes", status_code=201)
    async def create_episode(body: workflows.WorkflowRequest, request: Request) -> agenda.Episode:
        try:
            if body.preparation and body.editorial_mode == "legacy":
                _check_preparation(body.preparation)
            return agenda.from_workflow(await admit_workflow(body, request))
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.post("/episodes/{episode_id}/preview")
    async def preview_episode_update(episode_id: str, body: workflows.WorkflowPatch,
                                     request: Request) -> EpisodeUpdatePreview:
        try:
            row, changes = workflows.preview_workflow_update(episode_id, body)
            _check_publication_scope(request, body, row)
            return EpisodeUpdatePreview(episode=agenda.from_workflow({**row, **changes}), changes=changes)
        except KeyError as exc:
            raise _not_found(exc) from exc
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.patch("/episodes/{episode_id}")
    async def change_episode(episode_id: str, body: workflows.WorkflowPatch, request: Request) -> agenda.Episode:
        try:
            return agenda.from_workflow(await change_workflow(episode_id, body, request))
        except KeyError as exc:
            raise _not_found(exc) from exc
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.post("/episodes/{episode_id}/actions")
    async def episode_action(episode_id: str, body: EpisodeAction, request: Request) -> agenda.Episode:
        return await change_episode(episode_id, workflows.WorkflowPatch(cancel=True, expected_version=body.expected_version), request)

    @router.get("/capabilities")
    async def get_capabilities(request: Request) -> dict:
        categories, designs = await asyncio.to_thread(_catalog)
        editorial_categories, editorial_designs = _editorial_catalog()
        capabilities = await editorial_capabilities(authorized=request.state.schedule_editorial_operator)
        return {**capabilities, "categories": categories, "designs": designs, "formats": recordings.FORMATS,
                "editorial_categories": editorial_categories, "editorial_designs": editorial_designs,
                "accounts": await asyncio.to_thread(publications.list_accounts, get_publisher)}

    @router.post("/requests/preview")
    async def preview_request(body: RequestPreviewInput) -> RequestPreview:
        idea = body.idea.strip()
        if len(idea) < 3:
            return RequestPreview(idea=idea, issues=["Escribe el tema del encargo."])
        categories, designs = await asyncio.to_thread(_editorial_catalog if body.editorial_mode == "mcp_cli" else _catalog)
        category_path = body.category_path
        if not category_path:
            matching = {design["category_path"] for design in designs if design["design_id"] == body.design}
            if len(matching) == 1:
                category_path = matching.pop()
        selected = next((category for category in categories if category["category_path"] == category_path), None)
        if selected is None:
            return RequestPreview(idea=idea, issues=["Selecciona la categoría del encargo."])
        design = body.design or (selected["design_ids"][0] if len(selected["design_ids"]) == 1 else None)
        if design not in selected["design_ids"]:
            return RequestPreview(idea=idea, issues=["Selecciona un diseño disponible para esa categoría."])
        return RequestPreview(idea=idea, preparation=PreparationItem(category_path=category_path, design=design, topic=idea))

    @router.get("/render-candidates")
    async def list_render_candidates(query: str | None = None, category: str | None = None,
                                     include_blocked: bool = False, ready_only: bool = False,
                                     offset: Annotated[int, Query(ge=0)] = 0,
                                     limit: Annotated[int, Query(ge=1, le=200)] = 50) -> recordings.CandidatePage:
        return await asyncio.to_thread(recordings.list_candidates, get_recorder(), query=query,
            category=category or None, include_blocked=include_blocked, offset=offset, limit=limit, ready_only=ready_only)

    @router.post("/render-batches/preview")
    async def preview_recording(body: recordings.RecordingRequest) -> recordings.RecordingPreview:
        return await asyncio.to_thread(recordings.preview_recording, body, get_recorder())

    @router.post("/render-batches", status_code=202)
    async def create_recording(body: recordings.RecordingRequest, request: Request) -> recordings.RecordingBatch:
        try:
            return await recordings.create_batch(body, get_recorder(), get_producer(),
                origin=request.state.schedule_origin, actor=request.state.schedule_actor)
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.get("/render-batches/{batch_id}")
    async def get_recording(batch_id: str) -> recordings.RecordingBatch:
        try:
            return recordings.get_batch(batch_id)
        except KeyError as exc:
            raise _not_found(exc) from exc

    @router.get("/publication-candidates")
    async def list_publication_candidates(query: str | None = None, category: str | None = None,
                                          include_blocked: bool = False, pending_only: bool = False,
                                          offset: Annotated[int, Query(ge=0)] = 0,
                                          limit: Annotated[int, Query(ge=1, le=200)] = 50) -> publications.PublicationCandidatePage:
        return await asyncio.to_thread(publications.list_candidates, query=query, category=category or None,
            include_blocked=include_blocked, offset=offset, limit=limit, pending_only=pending_only)

    @router.post("/publications/preview")
    async def preview_publication(body: publications.PublicationRequest, request: Request) -> publications.PublicationPreview:
        require_publication(request)
        return await asyncio.to_thread(publications.preview_publication, body, get_publisher)

    @router.post("/publications", status_code=202)
    async def create_publication(body: publications.PublicationRequest, request: Request) -> agenda.Episode:
        require_publication(request)
        try:
            row = await publications.create_publication(body, get_publisher, origin=request.state.schedule_origin,
                actor=request.state.schedule_actor)
            return agenda.from_workflow(row)
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.get("/series")
    async def list_series() -> series.SeriesPage:
        return series.list_series()

    @router.post("/series/preview")
    async def preview_series(body: series.SeriesRule, request: Request) -> series.SeriesView:
        _check_publication_scope(request, body)
        try:
            _check_preparation(body.preparation, body.editorial_mode)
            return series.preview_new_series(body)
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.post("/series", status_code=201)
    async def create_series(body: series.SeriesRule, request: Request) -> series.SeriesView:
        _check_publication_scope(request, body)
        if body.editorial_mode == "mcp_cli" and executor_path():
            require_editorial_operator(request)
        try:
            _check_preparation(body.preparation, body.editorial_mode)
            return await series.create_series(body, origin=request.state.schedule_origin, actor=request.state.schedule_actor)
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.get("/series/{series_id}")
    async def read_series(series_id: str) -> series.SeriesView:
        try:
            return series.read_series(series_id)
        except KeyError as exc:
            raise _not_found(exc) from exc

    def check_series_change(row: dict, body, request: Request) -> None:
        _check_publication_scope(request, body)
        if executor_path() and (getattr(body, "editorial_mode", None) == "mcp_cli"
                or any(revision["rule"].get("editorial_mode") == "mcp_cli" for revision in row["rules"])):
            require_editorial_operator(request)
        if series.series_uses_publication(row):
            require_publication(request)
        if getattr(body, "preparation", None):
            mode = getattr(body, "editorial_mode", None) or row["rules"][-1]["rule"].get("editorial_mode", "legacy")
            _check_preparation(body.preparation, mode)

    @router.post("/series/{series_id}/preview")
    async def preview_series_change(series_id: str, body: series.SeriesPatch, request: Request) -> series.SeriesView:
        try:
            check_series_change(series.get_series_row(series_id), body, request)
            return series.preview_series_update(series_id, body)
        except KeyError as exc:
            raise _not_found(exc) from exc
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.patch("/series/{series_id}")
    async def change_series(series_id: str, body: series.SeriesPatch, request: Request) -> series.SeriesView:
        try:
            return await series.update_series(series_id, body,
                authorize=lambda row: check_series_change(row, body, request))
        except KeyError as exc:
            raise _not_found(exc) from exc
        except ValueError as exc:
            raise _conflict(exc) from exc

    @router.post("/series/{series_id}/actions")
    async def series_action(series_id: str, body: series.SeriesAction, request: Request) -> series.SeriesView:
        try:
            return await series.apply_series_action(series_id, body,
                authorize=lambda row: check_series_change(row, body, request))
        except KeyError as exc:
            raise _not_found(exc) from exc
        except ValueError as exc:
            raise _conflict(exc) from exc

    return router
