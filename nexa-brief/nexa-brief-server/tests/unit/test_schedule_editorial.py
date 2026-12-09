import io
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI, Request
from httpx import ASGITransport, AsyncClient
from PIL import Image

from src.config.settings import settings
from src.core.agente import flow
from src.core.data import collection
from src.core.task_ownership import TaskLease
from src.presentation.api.routers import agente
from src.schedule import api as schedule_api
from src.schedule.adapters import agents
from src.schedule.application import workflows
from src.schedule.auth import require_publication, require_schedule


async def test_gateway_scope_and_profile_are_independent_of_web_access(tmp_path, monkeypatch):
    app = FastAPI()

    @app.get("/agenda", dependencies=[Depends(require_schedule)])
    async def agenda(request: Request):
        return {"origin": request.state.schedule_origin}

    @app.post("/delivery", dependencies=[Depends(require_schedule)])
    async def delivery(request: Request):
        require_publication(request)
        return {"ok": True}

    token = "test-token-" * 4
    path = tmp_path / "schedule-test-secret"
    path.write_text(token)
    monkeypatch.setattr(settings, "schedule_mcp_token_file", path)
    monkeypatch.setattr(settings, "schedule_mcp_profile", "test-profile")
    monkeypatch.setattr(settings, "storage_profile_id", "test-profile")
    monkeypatch.setattr(settings, "schedule_mcp_actors", "operator")
    monkeypatch.setattr(settings, "nexa_internal_token", "test-web-only")
    headers = {
        "X-Nexa-Schedule": token,
        "X-Nexa-Schedule-Actor": "operator",
        "X-Nexa-Schedule-Scopes": "schedule:read schedule:write",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get("/agenda", headers=headers)).json() == {"origin": "mcp"}
        assert (await client.get("/agenda", headers={**headers, "X-Nexa-Schedule-Actor": "someone"})).status_code == 403
        assert (await client.post("/delivery", headers=headers)).status_code == 403
        headers["X-Nexa-Schedule-Scopes"] += " schedule:publish"
        assert (await client.post("/delivery", headers=headers)).status_code == 200
        monkeypatch.setattr(settings, "storage_profile_id", "other-profile")
        assert (await client.get("/agenda", headers=headers)).status_code == 403
        assert (await client.get("/agenda", headers={"X-Nexa-Internal": "test-web-only"})).json() == {"origin": "web"}


async def test_editorial_socket_admission_requires_a_trusted_operator(api_client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "nexa_internal_token", "test-internal-token")
    monkeypatch.setattr(schedule_api, "executor_path", lambda: tmp_path / "editorial.sock")
    body = {"request_id": "operator-access", "editorial_mode": "mcp_cli", "agent_model": "sonnet",
            "preparation": {"category_path": "node_actualidad", "design": "cara-a-cara", "topic": "Operator test", "agent": "claude"}}
    website = {"X-Nexa-Internal": "test-internal-token", "X-Nexa-Schedule-User": "operator@example.test"}
    url = "/api/v1/schedule/episodes"
    assert (await api_client.post(url, json=body, headers={**website, "X-Nexa-Schedule-Role": "editor"})).status_code == 403
    assert collection("schedule_episodes").list() == []
    owner = await api_client.post(url, json=body, headers={**website, "X-Nexa-Schedule-Role": "admin"})
    assert owner.status_code == 201, owner.text
    assert owner.json()["workflow"]["actor"] == "operator@example.test"


async def test_mcp_episode_is_visible_to_the_web_and_shared_edits_are_versioned(api_client, tmp_path, monkeypatch):
    token = "synthetic-gateway-token-" * 3
    token_file = tmp_path / "schedule-api-test-key"
    token_file.write_text(token)
    monkeypatch.setattr(settings, "schedule_mcp_token_file", token_file)
    monkeypatch.setattr(settings, "schedule_mcp_profile", "isolated-schedule-test")
    monkeypatch.setattr(settings, "storage_profile_id", "isolated-schedule-test")
    monkeypatch.setattr(settings, "schedule_mcp_actors", "schedule-test-operator")
    monkeypatch.setattr(settings, "nexa_internal_token", "synthetic-web-token")
    web = {"X-Nexa-Internal": "synthetic-web-token"}
    gateway = {"X-Nexa-Schedule": token, "X-Nexa-Schedule-Actor": "schedule-test-operator",
               "X-Nexa-Schedule-Scopes": "schedule:read schedule:write"}
    base = "/api/v1/schedule"
    body = {"request_id": "shared-web-mcp-example", "video_id": "shared-ready-video",
            "record_at": "2035-12-08T02:00:00-04:00", "timezone": "America/La_Paz", "formats": ["9x16"]}
    monkeypatch.setattr(workflows, "get_video", lambda key: SimpleNamespace(
        ready=True, title="Shared episode", category_path="node_atlas", design="resumen-geopolitico",
    ) if key == "shared-ready-video" else None)

    assert (await api_client.get(f"{base}/agenda")).status_code == 403
    assert (await api_client.post(f"{base}/episodes", headers=gateway, json={
        **body, "publish_at": "2035-12-08T07:00:00-04:00",
        "targets": [{"platform": "youtube", "account_alias": "test", "format": "9x16"}],
    })).status_code == 403
    created = await api_client.post(f"{base}/episodes", headers=gateway, json=body)
    assert created.status_code == 201, created.text
    episode_id = created.json()["episode_id"]
    assert (await api_client.post(f"{base}/episodes", headers=gateway, json=body)).json()["episode_id"] == episode_id
    agenda = (await api_client.get(f"{base}/agenda", headers=web)).json()
    assert [row["episode_id"] for row in agenda["episodes"]] == [episode_id]
    path = f"{base}/episodes/{episode_id}"
    episode = (await api_client.get(path, headers=web)).json()
    assert episode["origin"] == "mcp"
    changes = {"record_at": "2035-12-08T03:30:00-04:00", "expected_version": episode["version"]}
    updated = await api_client.patch(path, headers=web, json=changes)
    assert updated.status_code == 200, updated.text
    fresh = (await api_client.get(path, headers=gateway)).json()
    assert fresh["record_at"] == "2035-12-08T07:30:00+00:00"
    assert fresh["version"] > episode["version"]
    assert (await api_client.patch(path, headers=gateway, json=changes)).status_code == 409


async def test_scheduled_cli_keeps_job_and_waits_for_editorial_approval(monkeypatch):
    monkeypatch.setattr(settings, "schedule_editorial_enabled", True)
    monkeypatch.setattr(settings, "schedule_editorial_models_codex", "gpt-6.2-sol")
    create_calls = []
    sent = []
    stage = {"estado": "needs_input", "etapa": "investigacion"}

    async def create(body, idempotency_key):
        create_calls.append((body.topic, idempotency_key))
        return {"job_id": "editorial-production"}

    async def status(job_id):
        assert job_id == "editorial-production"
        return stage

    async def instructions(job_id):
        return {"job_id": job_id, "instruction": "research"}

    async def submit(job_id, body):
        sent.append((job_id, body))
        stage.update(estado="needs_review", etapa="revision")

    async def result(job_id):
        return {"listo_para_grabar": True, "video_id": "ready-video"}

    async def produce(row, phase, contract):
        assert (row["agent_model"], phase, contract["instruction"]) == ("gpt-6.2-sol", "investigacion", "research")
        return {"markdown": "test", "fuentes": []}

    monkeypatch.setattr(agente, "create_job", create)
    monkeypatch.setattr(agente, "get_job_status", status)
    monkeypatch.setattr(agente, "get_job_instructions", instructions)
    monkeypatch.setattr(agente, "submit_research", submit)
    monkeypatch.setattr(agente, "get_job_result", result)
    monkeypatch.setattr(agents, "_produce_payload", produce)
    row = await workflows.create_workflow(workflows.WorkflowRequest(
        request_id="cli-request", editorial_mode="mcp_cli", agent_model="gpt-6.2-sol",
        preparation={"category_path": "node_atlas", "design": "resumen-geopolitico", "topic": "A scheduled test"},
        prepare_at="2026-12-08T00:05:00-04:00",
    ), None)
    assert create_calls == []
    key = row["workflow_id"]
    now = datetime(2026, 12, 8, 4, 4, tzinfo=timezone.utc)
    await workflows.process_workflows(None, SimpleNamespace(), now=now)
    assert key not in agents._tasks
    await workflows.process_workflows(None, SimpleNamespace(), now=now.replace(minute=5))
    await agents._tasks[key]
    await agents._prepare(key, allow_generation=False)
    stored = collection("schedule_episodes").get(key)
    assert stored["editorial_state"] == "needs_review"
    assert not stored.get("video_id")
    stage.update(estado="completed", etapa="listo")
    await agents._prepare(key, allow_generation=False)
    stored = collection("schedule_episodes").get(key)
    assert stored["editorial_state"] == "ready" and stored["video_id"] == "ready-video"
    assert len(create_calls) == len(sent) == 1


async def test_interrupted_background_phase_is_resumed_once(tmp_path, monkeypatch):
    monkeypatch.setattr(agents, "executor_path", lambda: tmp_path / "editorial.sock")
    row = await workflows.create_workflow(workflows.WorkflowRequest(
        request_id="recover-background", editorial_mode="mcp_cli", agent_model="sonnet",
        preparation={"category_path": "node_actualidad", "design": "cara-a-cara", "topic": "Retry voice", "agent": "claude"},
    ), None)
    key = row["workflow_id"]
    production = "voice-production"
    await workflows._update(key, state="preparing", editorial_production_id=production)
    await collection("explainer_productions").insert({"production_id": production, "error": "voz interrumpida; usa Reintentar"})
    retried = []

    async def status(job_id):
        return {"estado": "failed", "etapa": "medios"}

    async def retry(job_id):
        retried.append(job_id)

    monkeypatch.setattr(agente, "get_job_status", status)
    monkeypatch.setattr(agente, "retry_job", retry)
    await agents._prepare(key, allow_generation=False)
    await agents._run(key, None, SimpleNamespace(release=lambda: None))
    assert retried == [production]
    assert workflows._rows().get(key)["state"] == "attention"
    assert workflows._rows().get(key)["resume_supported"]

    await workflows.update_workflow(key, workflows.WorkflowPatch(resume=True))
    await agents._prepare(key, allow_generation=False)
    assert retried == [production, production]
    assert not workflows._rows().get(key)["editorial_retry_requested"]


async def test_prepared_script_stays_in_queue_until_voice_is_free(tmp_path, monkeypatch):
    monkeypatch.setattr(agents, "executor_path", lambda: tmp_path / "editorial.sock")
    episode = await workflows.create_workflow(workflows.WorkflowRequest(
        request_id="wait-for-voice", editorial_mode="mcp_cli", agent_model="sonnet",
        preparation={"category_path": "node_actualidad", "design": "cara-a-cara", "topic": "Queued voice", "agent": "claude"},
    ), None)
    key = episode["workflow_id"]
    await workflows._update(key, editorial_production_id="queued-production", executor_stage="guion", executor_task_id="saved-script")
    await collection("explainer_productions").insert({"production_id": "current-production", "agente_audio": "running"})
    running = TaskLease("agente-audio", "current-production")
    submitted = []

    async def status(_):
        return {"estado": "needs_input", "etapa": "guion"}

    async def submit(job_id, *, body):
        submitted.append((job_id, body))
        return {"estado": "processing"}

    async def payload(*_):
        return {"segmentos": []}

    monkeypatch.setattr(agente, "get_job_status", status)
    monkeypatch.setattr(agente, "get_job_instructions", payload)
    monkeypatch.setattr(agente, "submit_script", submit)
    monkeypatch.setattr(agents, "_produce_payload", payload)
    assert running.acquire()
    try:
        await agents._prepare(key, allow_generation=True)
        waiting = workflows._rows().get(key)
        assert waiting["editorial_state"] == "executor_queued" and waiting["executor_task_id"] == "saved-script"
        assert submitted == []
    finally:
        running.release()
    await agents._prepare(key, allow_generation=True)
    assert submitted == [("queued-production", {"segmentos": []})]


async def test_unverified_images_stop_before_starting_a_cli(monkeypatch):
    monkeypatch.setattr(agents, "executor_path", lambda: None)
    monkeypatch.setattr(settings, "schedule_editorial_enabled", True)
    assert not (await agents.editorial_capabilities())["image_generation"]["available"]


async def test_generated_image_uses_the_existing_media_contract(tmp_path, monkeypatch):
    video = tmp_path / "video"
    video.mkdir()
    record = {"production_id": "production", "video_id": "video", "design": "cara-a-cara"}
    updated = []

    async def update(key, **patch):
        updated.append((key, patch))

    producer = SimpleNamespace(_root=lambda _: tmp_path, _update=update)
    image = io.BytesIO()
    Image.new("RGB", (640, 512), "#22666a").save(image, "JPEG")
    monkeypatch.setattr(flow, "_download", lambda _: pytest.fail("generated artifacts do not use URL downloads"))
    for index in range(1, 5):
        ident = f"codex-image-{index:02d}"
        item = {"id": ident, "muestra": "Concept illustration", "licencia": "Generated", "credito": "Codex"}
        result = await flow.deliver_media(producer, record, [item], finalize=index == 4,
                                          generated_images={ident: image.getvalue()})
        assert result["guardadas"] == [ident]
        assert len(updated) == (1 if index == 4 else 0)
    assert updated[0][1]["agente_stage"] == "escenas"
    assert all(row["source"] == "codex_image_generation" for row in json.loads((video / "licencias.json").read_text())["medios"])
