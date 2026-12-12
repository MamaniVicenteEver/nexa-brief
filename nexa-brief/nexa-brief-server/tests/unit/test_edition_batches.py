"""Exercise durable all-language requests through both authenticated entrances."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.config.settings import settings
from src.core.data import collection
from src.editorial import api, edition_batches, requests
from src.presentation.api.routers import agente, explainer

WEB = {"X-Nexa-Internal": "test-internal", "X-Nexa-Schedule-User": "editor@example.test",
       "X-Nexa-Schedule-Role": "admin"}
MCP = {"X-Nexa-Agente": "gateway-secret"}
AGENT = {"provider": "codex", "model": "test-model", "effort": "high"}


class Editions:
    actions = None

    def __init__(self):
        self.actions = {"en-US": "review", "pt-BR": "create", "zh-CN": "create", "zh-TW": "create"}
        self.revision = "source-1"
        self.reconcile = AsyncMock()

    def source_revision(self, _):
        return self.revision

    def supported_locales(self, _):
        return list(self.actions)

    def _video(self, _):
        return SimpleNamespace(design="rough")

    async def preflight(self, video, locale, **_):
        return {"video_id": video, "locale": locale, "source_revision": self.revision, "ready": True,
                "next_action": self.actions[locale], "revision": "rev-001" if self.actions[locale] == "review" else None,
                "issues": []}


def setup(monkeypatch):
    monkeypatch.setattr(settings, "nexa_internal_token", WEB["X-Nexa-Internal"])
    monkeypatch.setattr(agente, "_agent_token", lambda: MCP["X-Nexa-Agente"])
    monkeypatch.setattr(requests, "check_agent", AsyncMock())
    monkeypatch.setattr(edition_batches, "default_agent", AsyncMock(return_value=requests.AgentOptions(**AGENT)))
    monkeypatch.setattr(agente, "_own", lambda _: {"video_id": "qr", "agente_stage": "listo"})
    service = Editions()
    monkeypatch.setattr(api, "get_edition_service", lambda: service)
    monkeypatch.setattr(explainer, "get_edition_service", lambda: service)
    return service


async def test_web_and_mcp_share_a_persisted_batch_and_do_not_redispatch(api_client, monkeypatch):
    service = setup(monkeypatch)
    web = "/api/v1/editorial/edition-batches"
    mcp = "/api/v1/agente/jobs/qr-original/edition-batch"
    body = {"request_id": "all-editions-qr", "video_id": "qr", "locale": "all_supported", "agent": AGENT}
    queued = await api_client.post(web, json=body, headers=WEB)
    assert queued.status_code == 202, queued.text
    batch_id = queued.json()["id"]
    again = await api_client.post(mcp, json={"actor": "alice"}, headers=MCP)
    assert again.json()["id"] == batch_id
    assert len(requests.batches().list({"kind": "edition_batch"})) == 1
    assert (await api_client.get(mcp)).status_code == 403

    # The worker reloads the job from storage after both HTTP requests end.
    monkeypatch.setattr(requests, "process_edition", AsyncMock())
    await requests.process_requests()
    await requests.process_requests()
    children = requests.edition_requests({"kind": "edition"})
    assert sorted(row["payload"]["locale"] for row in children) == ["pt-BR", "zh-both"]
    assert (await api_client.get(mcp, headers=MCP)).json()["state"] == "running"

    # A finished editorial task is still producing until the edition can be reviewed.
    for child in children:
        await requests.update(child, state="completed")
    service.actions.update({"zh-CN": "wait", "zh-TW": "wait", "pt-BR": "wait"})
    await requests.process_requests()
    view = (await api_client.get(web + "?video_id=qr", headers=WEB)).json()
    assert {e["locale"]: e["state"] for e in view["editions"]} == {
        "en-US": "review", "pt-BR": "producing", "zh-CN": "producing", "zh-TW": "producing",
    }
    service.actions = {locale: "review" for locale in service.actions}
    await requests.process_requests()
    view = (await api_client.get(mcp, headers=MCP)).json()
    assert view["id"] == batch_id and view["state"] == "completed"
    assert len(requests.edition_requests({"kind": "edition"})) == 2


async def test_batch_waits_for_original_and_fixes_the_source_revision(monkeypatch):
    service = setup(monkeypatch)
    await collection("explainer_productions").insert({"production_id": "source", "agente_stage": "guion"})
    row = await edition_batches.create(service, "qr", "alice", requests.AgentOptions(**AGENT), production_id="source")
    await requests.process_requests()
    assert requests.batches().get(row["id"])["stage"] == "original"
    assert requests.edition_requests({"kind": "edition"}) == []
    await collection("explainer_productions").update("source", {"agente_stage": "listo"})
    await requests.process_requests()
    saved = requests.batches().get(row["id"])
    assert saved["source_revision"] == "source-1"
    assert saved["locales"] == ["en-US", "pt-BR", "zh-CN", "zh-TW"]
    monkeypatch.setattr(requests, "process_edition", AsyncMock())
    service.revision = "source-2"
    await requests.process_requests()
    assert requests.batches().get(row["id"])["stage"] == "source_changed"


async def test_mcp_new_video_links_background_preparation_and_batch(monkeypatch):
    from src.schedule.adapters.storage import episodes

    setup(monkeypatch)
    monkeypatch.setattr("src.schedule.adapters.agents.executor_path", lambda: "/tmp/executor.sock")
    body = agente.JobRequest(category="node_tech", design="rough", topic="Cómo funcionan los códigos QR",
                             editions="all_supported", edition_actor="alice")
    record = {"production_id": "origin", "video_id": "qr"}
    workflow, batch = await agente._persistent_editions(body, None, record, requests.AgentOptions(**AGENT))
    again, same_batch = await agente._persistent_editions(body, None, record, requests.AgentOptions(**AGENT))
    stored = episodes.get(workflow["workflow_id"])
    assert stored["editorial_production_id"] == "origin"
    assert stored["editorial_mode"] == "mcp_cli" and stored["editions"] == "all_supported"
    assert batch["production_id"] == "origin" and batch["stage"] == "original"
    assert again["workflow_id"] == workflow["workflow_id"]
    assert same_batch["id"] == batch["id"]
