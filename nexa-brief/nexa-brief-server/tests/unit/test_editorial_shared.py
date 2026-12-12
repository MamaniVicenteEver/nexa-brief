"""Cover the shared web entry points using the real catalogs and isolated stores."""

from unittest.mock import AsyncMock

from src.config.settings import settings
from src.editorial import api, requests
from src.presentation.api.routers import agent_image_catalog

AGENT = {"provider": "codex", "model": "test-model", "effort": "high"}
WEB = {"X-Nexa-Internal": "test-internal", "X-Nexa-Schedule-User": "first@example.test",
       "X-Nexa-Schedule-Role": "admin"}


async def test_catalog_and_image_job_share_design_and_keep_idempotency(api_client, monkeypatch):
    monkeypatch.setattr(settings, "nexa_internal_token", WEB["X-Nexa-Internal"])
    monkeypatch.setattr(requests, "check_agent", AsyncMock())
    url = "/api/v1/editorial"
    available = await api_client.get(url + "/capabilities?category=node_tech", headers=WEB)
    assert available.status_code == 200, available.text
    assert available.json()["video_designs"][0]["id"] == "rough"
    assert available.json()["image_designs"][0]["id"] == "image-nodetech-rough"
    empty = (await api_client.get(url + "/capabilities?category=node_new", headers=WEB)).json()
    assert empty["video_designs"] == empty["image_designs"] == []

    body = {"request_id": "img-rough-test", "agent": AGENT, "image": {
        "category_id": "node_tech", "design_id": "image-nodetech-rough",
        "topic": "Cómo funcionan los códigos QR", "format": "4:5", "post_type": "carousel",
    }}
    created = await api_client.post(url + "/images", headers=WEB, json=body)
    assert created.status_code == 202, created.text
    job = created.json()
    assert job["state"] == "queued"
    assert (await api_client.post(url + "/images", headers=WEB, json=body)).json() == job
    invalid = {**body, "image": {**body["image"], "category_id": "node_economy"}}
    assert (await api_client.post(url + "/images", headers=WEB, json=invalid)).status_code == 422
    user = {**WEB, "X-Nexa-Schedule-User": "second@example.test"}
    assert (await api_client.get(url + f"/jobs/{job['id']}", headers=user)).status_code == 404

    # A web request opens the real MCP image job and receives its real stage contract.
    fake_executor = AsyncMock(return_value=None)
    monkeypatch.setattr(requests, "payload", fake_executor)
    await requests.process_requests()
    saved = requests.requests().get(job["id"])
    stage = agent_image_catalog.image_job_instructions(saved["image_job_id"])
    assert stage["post_type"] == "carousel"
    assert fake_executor.await_args.args[1] == stage["stage"]


async def test_editions_reuse_current_result_and_deduplicate_active_request(api_client, monkeypatch):
    monkeypatch.setattr(settings, "nexa_internal_token", WEB["X-Nexa-Internal"])
    monkeypatch.setattr(requests, "check_agent", AsyncMock())
    check = AsyncMock(return_value={
        "ready": True, "next_action": "create", "video_id": "qr", "locale": "zh-CN",
        "source_revision": "hash", "issues": [],
    })
    monkeypatch.setattr(api, "get_edition_service", lambda: type("Service", (), {"preflight": check})())
    url = "/api/v1/editorial/editions"
    body = {"request_id": "edition-test", "video_id": "qr", "locale": "zh-CN", "agent": AGENT}

    queued = await api_client.post(url, headers=WEB, json=body)
    assert queued.status_code == 202, queued.text
    second = await api_client.post(url, headers=WEB, json={**body, "request_id": "another-test"})
    assert second.json() == queued.json()
    assert check.await_args.kwargs["external_editorial"] is True
    check.return_value = {**check.return_value, "next_action": "review", "revision": "rev-001"}
    result = await api_client.post(url, headers=WEB, json=body)
    assert result.json()["revision"] == "rev-001"
    assert result.json()["state"] == "completed"


async def test_studio_handoff_is_limited_to_episode_revision_and_first_mcp_actor(api_client, monkeypatch):
    from types import SimpleNamespace
    from src.core.explainer.editions import external_editorial, external_submission
    from src.presentation.api.routers import agente, explainer

    monkeypatch.setattr(settings, "nexa_internal_token", WEB["X-Nexa-Internal"])
    monkeypatch.setattr(agente, "_agent_token", lambda: "gateway-secret")
    check = AsyncMock(return_value={
        "ready": True, "next_action": "create", "video_id": "qr", "locale": "zh-CN",
        "source_revision": "source-v1", "issues": [],
    })
    edition = SimpleNamespace(source_revision="source-v1")
    service = SimpleNamespace(preflight=check, _prepare=lambda video, locale: (
        SimpleNamespace(path=video), None, None, edition,
    ))
    monkeypatch.setattr(api, "get_edition_service", lambda: service)
    monkeypatch.setattr(explainer, "get_edition_service", lambda: service)
    monkeypatch.setattr(external_editorial, "editorial_context", lambda path, entry: ({
        "source_revision": entry.source_revision, "source_hash": "hash", "locale": "zh-CN",
    }, None))
    submit = AsyncMock(return_value={"accepted": True, "revision": "rev-001"})
    monkeypatch.setattr(external_submission, "submit_external", submit)

    response = await api_client.post("/api/v1/editorial/editions/handoff", headers=WEB,
                                     json={"video_id": "qr", "locale": "zh-CN"})
    assert response.status_code == 201, response.text
    code = response.json()["code"]
    assert requests.requests().get(code) is None
    headers = {"X-Nexa-Agente": "gateway-secret"}
    url = "/api/v1/agente/studio-editions"
    claim = {"code": code, "actor": "external-alice"}
    assert (await api_client.post(url + "/context", json=claim)).status_code == 403
    assert (await api_client.post(url + "/context", headers=headers, json=claim)).json()["locale"] == "zh-CN"
    denied = await api_client.post(url + "/context", headers=headers, json={**claim, "actor": "external-bob"})
    assert denied.status_code == 404
    delivery = {**claim, "source_revision": "source-v1", "source_hash": "hash", "output": {"locale": "zh-CN"}}
    assert (await api_client.post(url + "/deliver", headers=headers, json=delivery)).json()["accepted"]
    assert (await api_client.post(url + "/deliver", headers=headers, json=delivery)).json()["accepted"]
    submit.assert_awaited_once()
    edition.source_revision = "source-v2"
    assert (await api_client.post(url + "/context", headers=headers, json=claim)).status_code == 409


async def test_create_category_keeps_empty_mcp_capabilities_until_design_is_registered(api_client, tmp_path, monkeypatch):
    import json
    from src.core import categories

    config = tmp_path / "niches.json"
    config.write_text('{"categories": {}, "niches": {}}', encoding="utf-8")
    monkeypatch.setattr(settings, "nexa_internal_token", WEB["X-Nexa-Internal"])
    monkeypatch.setattr(settings, "niches_path", config)
    monkeypatch.setattr(settings, "templates_dir", tmp_path / "templates")
    monkeypatch.setattr(categories, "_NICHES_PATH", config)
    response = await api_client.post("/api/v1/categories", headers=WEB,
                                     json={"display_name": "Node Ensayo", "language": "es-419"})
    assert response.status_code == 201, response.text
    assert response.json()["editorial"] == {"video": False, "image": False}
    assert "node_ensayo" in json.loads(config.read_text())["categories"]
    check = await api_client.get("/api/v1/editorial/capabilities?category=node_ensayo", headers=WEB)
    assert check.json()["video_designs"] == check.json()["image_designs"] == []


async def test_mandarin_handoff_validates_both_before_production_and_keeps_scope(api_client, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from src.editorial import edition_scope
    from src.presentation.api.routers import agente, explainer

    monkeypatch.setattr(settings, "nexa_internal_token", WEB["X-Nexa-Internal"])
    monkeypatch.setattr(agente, "_agent_token", lambda: "gateway-secret")
    checks = {target: "create" for target in edition_scope.CHINESE}

    async def preflight(video, locale, **kwargs):
        return {"ready": True, "next_action": checks[locale], "video_id": video, "locale": locale,
                "source_revision": "source-v1", "revision": None, "issues": []}

    service = SimpleNamespace(
        preflight=preflight,
        _prepare=lambda video, locale: (SimpleNamespace(path=tmp_path), None, None,
                                        SimpleNamespace(locale=locale, source_revision="source-v1")),
        list=lambda _: {"locales": [{"locale": target, "status": checks[target]} for target in checks]},
    )
    monkeypatch.setattr(api, "get_edition_service", lambda: service)
    monkeypatch.setattr(explainer, "get_edition_service", lambda: service)

    def editorial_context(path, edition):
        return {"source_revision": edition.source_revision, "source_hash": edition.locale + "-hash",
                "locale": edition.locale, "attribution": {}, "story": {}, "output_schema": {}, "flow": {}}, None

    def validate(path, edition, revision, content_hash, body):
        assert content_hash == edition.locale + "-hash"
        return SimpleNamespace(model_dump=lambda: body), {}

    async def submit(service, video, locale, revision, content_hash, body, **options):
        checks[locale] = "review"
        return {"accepted": True, "revision": "rev-001", "locale": locale}

    producer = AsyncMock(side_effect=submit)
    monkeypatch.setattr(edition_scope.external_editorial, "editorial_context", editorial_context)
    monkeypatch.setattr(edition_scope.external_editorial, "validate_external_output", validate)
    monkeypatch.setattr(edition_scope.external_submission, "submit_external", producer)

    response = await api_client.post("/api/v1/editorial/editions/handoff", headers=WEB,
                                     json={"video_id": "qr", "locale": edition_scope.BOTH})
    assert response.status_code == 201, response.text
    headers = {"X-Nexa-Agente": "gateway-secret"}
    claim = {"code": response.json()["code"], "actor": "alice"}
    url = "/api/v1/agente/studio-editions"
    context = (await api_client.post(url + "/context", headers=headers, json=claim)).json()
    assert context["requested_locales"] == ["zh-CN", "zh-TW"]
    assert "output_schema" in context["common"]
    cn = {"segments": [{"id": "s1", "text": "万维网是什么？"}]}
    tw = {"segments": [{"id": "s1", "text": "全球資訊網是什麼？"}]}
    delivery = {**claim, "source_revision": "source-v1", "source_hash": context["source_hash"],
                "output": {"editions": {"zh-CN": cn, "zh-TW": tw}}}
    invalid = (await api_client.post(url + "/deliver", headers=headers, json=delivery)).json()
    assert not invalid["accepted"]
    assert "segments" in invalid["errors"]
    producer.assert_not_awaited()
    tw["segments"][0]["text"] = "萬維網是什麼？"
    delivered = (await api_client.post(url + "/deliver", headers=headers, json=delivery)).json()
    assert delivered["accepted"]
    assert [call.args[2] for call in producer.await_args_list] == ["zh-CN", "zh-TW"]
    assert (await api_client.post(url + "/deliver", headers=headers, json=delivery)).json() == delivered
    assert producer.await_count == 2
    status = (await api_client.post(url + "/status", headers=headers, json=claim)).json()
    assert {row["locale"]: row["status"] for row in status["editions"]} == {"zh-CN": "review", "zh-TW": "review"}
