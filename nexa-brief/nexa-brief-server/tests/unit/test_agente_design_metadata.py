"""Private design metadata permits gateway compatibility for existing jobs."""
import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from src.presentation.api.routers import agente


def test_job_request_uses_english_attributes_and_keeps_the_wire_contract():
    request = agente.JobRequest(categoria="node_atlas", diseno="atlas-cinematico",
                                tema="A valid topic", estilo="claro", voz="Orus")
    assert request.category == "node_atlas"
    assert request.design == "atlas-cinematico"
    assert request.style == "claro" and request.voice == "Orus"
    assert request.model_dump(by_alias=True, exclude_none=True) == {
        "categoria": "node_atlas", "diseno": "atlas-cinematico", "tema": "A valid topic",
        "detalles": "", "estilo": "claro", "voz": "Orus", "use_template_audio": False,
    }
    assert agente.crear is agente.create_job
    assert agente.instrucciones is agente.get_job_instructions
    assert agente.require_agente is agente.require_agent
    assert {route.name for route in agente.router.routes} >= {"crear", "instrucciones", "guion", "escenas"}


@pytest.mark.asyncio
async def test_stage_instructions_include_private_design_key(monkeypatch, tmp_path):
    record = {"design": "atlas-cinematico", "agente_stage": "investigacion"}
    monkeypatch.setattr(agente, "_own", lambda _id: record)
    monkeypatch.setattr(agente, "get_producer", lambda: object())
    for name in ("recover_audio", "recover_media", "recover_post"):
        monkeypatch.setattr(agente.flow, name, AsyncMock(return_value=record))
    monkeypatch.setattr(agente.flow, "public_status", lambda _record: {"estado": "needs_input"})
    monkeypatch.setattr(agente.flow, "root_of", lambda *_: tmp_path)
    monkeypatch.setattr(agente.flow, "brief", lambda *_args, **_kwargs: {"etapa": "investigacion"})

    result = await agente.instrucciones("internal-id")

    assert result["_design_key"] == "atlas-cinematico"
    assert result["etapa"] == "investigacion"


@pytest.mark.asyncio
async def test_capabilities_require_a_compatible_producer(monkeypatch):
    monkeypatch.setattr(agente, "get_producer", lambda: SimpleNamespace(submit=lambda: None))
    assert await agente.agent_capabilities() == {"idempotent_creation": 0}

    async def submit(*, mcp_creation_key=None, mcp_request_digest=None):
        return None

    async def create(*, creation_key=None, request_digest=None):
        return None

    monkeypatch.setattr(agente, "get_producer", lambda: SimpleNamespace(submit=submit))
    monkeypatch.setattr(agente.catalog, "load", lambda: {"categorias": [{"disenos": [{"id": "rough"}]}]})
    monkeypatch.setattr(agente.design_adapters, "optional", lambda _: SimpleNamespace(create=create))
    assert await agente.agent_capabilities() == {"idempotent_creation": 1}
    monkeypatch.setattr(agente.design_adapters, "optional", lambda _: SimpleNamespace(create=lambda: None))
    assert await agente.agent_capabilities() == {"idempotent_creation": 0}


@pytest.mark.asyncio
async def test_idempotent_creation_reuses_completed_record_and_rejects_conflicts(monkeypatch):
    rows = []
    lock = asyncio.Lock()

    @asynccontextmanager
    async def named_lock(_name):
        async with lock:
            yield

    async def update(production_id, **patch):
        next(row for row in rows if row["production_id"] == production_id).update(patch)

    producer = SimpleNamespace(
        _col=lambda: SimpleNamespace(list=lambda: list(rows)),
        _update=update, get=lambda production_id: next((r for r in rows if r["production_id"] == production_id), None),
        recover_interrupted=AsyncMock(),
    )
    async def create(_producer, **kwargs):
        await asyncio.sleep(0)
        row = {"production_id": "prod-1", "mcp_creation_key": kwargs["creation_key"],
               "mcp_request_digest": kwargs["request_digest"], "mcp_creation_complete": False}
        rows.append(row)
        return row

    from src.core.explainer import runtime
    monkeypatch.setattr(runtime, "named_lock", named_lock)
    monkeypatch.setattr(agente, "get_producer", lambda: producer)
    monkeypatch.setattr(agente.catalog, "find", lambda *_: (None, {"id": "rough", "requiere_personaje": False}))
    monkeypatch.setattr(agente.design_adapters, "optional", lambda _: SimpleNamespace(plan_request=lambda x: (x, False, [])))
    monkeypatch.setattr(agente.flow, "create", create)
    monkeypatch.setattr(agente.flow, "brief", lambda *_: {"etapa": "investigacion"})
    request = agente.JobRequest(categoria="node_tech", diseno="rough", tema="Valid topic")
    key = "a" * 48

    first, second = await asyncio.gather(agente.create_job(request, key), agente.create_job(request, key))
    assert first["job_id"] == second["job_id"] == "prod-1"
    assert len(rows) == 1 and rows[0]["mcp_creation_complete"] is True
    assert await agente.agent_creation_status(agente.CreationStatusRequest(request_key=key)) == {"state": "ready"}
    assert await agente.agent_creation_status(agente.CreationStatusRequest(request_key="b" * 48)) == {"state": "not_found"}
    with pytest.raises(HTTPException) as conflict:
        await agente.create_job(request.model_copy(update={"topic": "Different topic"}), key)
    assert conflict.value.status_code == 409
    rows[0]["mcp_creation_complete"] = False
    assert await agente.agent_creation_status(agente.CreationStatusRequest(request_key=key)) == {"state": "incomplete"}
    with pytest.raises(HTTPException) as interrupted:
        await agente.create_job(request, key)
    assert interrupted.value.status_code == 409 and interrupted.value.detail["codigo"] == "ERR_NEEDS_REVIEW"
    assert len(rows) == 1
    rows.clear()
    producer._update = AsyncMock()  # Simulate a storage adapter that did not persist the completion marker.
    with pytest.raises(HTTPException) as unsaved:
        await agente.create_job(request, "c" * 48)
    assert unsaved.value.status_code == 503 and rows[0]["mcp_creation_complete"] is False
    with pytest.raises(HTTPException) as unresolved:
        await agente.create_job(request, "c" * 48)
    assert unresolved.value.detail["codigo"] == "ERR_NEEDS_REVIEW" and len(rows) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("ready,publish_ready", [(True, True), (False, True), (True, False)])
async def test_result_requires_recordable_video_with_editorial_metadata(monkeypatch, ready, publish_ready):
    from src.core.explainer import catalog

    record = {"agente_stage": "listo", "video_id": "video", "design": "binary",
              "category_path": "node_history", "topic": "Historia"}
    monkeypatch.setattr(agente, "_own", lambda _: record)
    monkeypatch.setattr(catalog, "get_video", lambda _: SimpleNamespace(ready=ready, publish_ready=publish_ready))

    if not (ready and publish_ready):
        with pytest.raises(HTTPException) as failure:
            await agente.get_job_result("production")
        assert failure.value.status_code == 409
        assert failure.value.detail["codigo"] == "ERR_NEEDS_REVIEW"
        return

    result = await agente.get_job_result("production")
    assert result["listo_para_grabar"] is True
    assert result["grabado"] is False
