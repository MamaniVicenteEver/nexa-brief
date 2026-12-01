from pathlib import Path
import json
import shutil
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.adapters.data.publication_factory import build_publication_components
from src.adapters.data.local_image_post_resources import LocalImagePostResources
from src.config.settings import settings
from src.core.image_posts.agent_jobs import ImageAgentJobs, ImageJobError
from src.core.image_posts.designs import list_image_designs
from src.core.image_posts.models import PostStatus
from src.core.image_posts.errors import ImagePostError
from src.presentation.api.routers import agent_image_catalog


DESIGNS = Path(__file__).resolve().parents[3] / "src/designs"


def payloads():
    return {
        "research": {"facts": [{"id": "fact_1", "text": "El fabricante anunció 42 modelos nuevos.",
                                "source_name": "Fuente de prueba", "url": "https://example.org/news",
                                "locator": "Párrafo 1"}]},
        "copy": {"headline": "Anuncian 42 modelos nuevos", "body": "El fabricante presentó su nueva gama.",
                 "stat": "42", "fact_ids": ["fact_1"]},
        "media": {"assets": []},
        "slides": {"layout": "hero"},
        "publication": {"title": "Presentan 42 modelos", "facebook_caption": "Presentan 42 modelos nuevos.",
                        "instagram_caption": "Presentan 42 modelos nuevos.", "alt_text": "Un dato sobre 42 modelos.",
                        "hashtags": ["#tecnologia"], "fact_ids": ["fact_1"]},
    }


@pytest.fixture
def isolated_settings(monkeypatch):
    monkeypatch.setattr(settings, "storage_profile_dir", None)
    monkeypatch.setattr(settings, "storage_layout_version", 1)
    monkeypatch.setattr(settings, "publication_backend", "json")
    monkeypatch.setattr(settings, "media_backend", "filesystem")
    monkeypatch.setattr(settings, "image_styles_dir", None)


def test_profile_style_override_and_packaged_fallback(tmp_path, isolated_settings, monkeypatch):
    directory = tmp_path / "styles"
    directory.mkdir()
    shared = Path(__file__).resolve().parents[3] / "src/skills/image_posts/styles"
    shutil.copytree(shared / "fonts", directory / "fonts")
    packaged = DESIGNS / "nodetech_img/rough/profiles/style.json"
    raw = json.loads(packaged.read_text())
    raw["brand"]["name"] = "Marca del perfil"
    (directory / "node_tech.json").write_text(json.dumps(raw))
    monkeypatch.setattr(settings, "image_styles_dir", directory)
    resources = LocalImagePostResources()
    assert resources.get_style("node_tech").brand["name"] == "Marca del perfil"
    assert len(resources.list_styles("node_tech")) == 1
    (directory / "node_tech.json").unlink()
    assert resources.get_style("node_tech").brand["name"] != "Marca del perfil"


@pytest.mark.asyncio
async def test_agent_job_stage_order_and_idempotency(tmp_path, isolated_settings):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    created = await jobs.create(design, "Una noticia de tecnología", "4:5", "a" * 48)
    assert (await jobs.create(design, "Una noticia de tecnología", "4:5", "a" * 48))["job_id"] == created["job_id"]
    with pytest.raises(ImageJobError, match="otro contenido"):
        await jobs.create(design, "Una noticia diferente", "4:5", "a" * 48)
    with pytest.raises(ImageJobError, match="etapa pendiente"):
        await jobs.submit(design, created["job_id"], "copy", payloads()["copy"])
    for stage, payload in payloads().items():
        current = await jobs.submit(design, created["job_id"], stage, payload)
        repeated = await jobs.submit(design, created["job_id"], stage, payload)
        assert current["revision"] == repeated["revision"]
    assert set(current["outputs"]) == set(payloads())


@pytest.mark.asyncio
async def test_agent_job_rejects_unsupported_numbers(tmp_path, isolated_settings):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    job = await jobs.create(design, "Una noticia de tecnología", "4:5", "b" * 48)
    await jobs.submit(design, job["job_id"], "research", payloads()["research"])
    copy = {**payloads()["copy"], "headline": "Anuncian 900 modelos"}
    with pytest.raises(ImageJobError, match="sin respaldo"):
        await jobs.submit(design, job["job_id"], "copy", copy)


@pytest.mark.asyncio
async def test_agent_copy_rejects_a_stat_that_cannot_fit(tmp_path, isolated_settings):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    job = await jobs.create(design, "Una noticia de tecnología", "4:5", "e" * 48)
    await jobs.submit(design, job["job_id"], "research", payloads()["research"])
    copy = {**payloads()["copy"], "stat": "42 modelos"}
    with pytest.raises(ImageJobError) as error:
        await jobs.submit(design, job["job_id"], "copy", copy)
    assert error.value.code == "ERR_INVALID_INPUT"
    assert any(field["campo"] == "stat" for field in error.value.fields)
    assert "copy" not in jobs.get(job["job_id"])["outputs"]


@pytest.mark.asyncio
async def test_agent_topic_creates_and_renders_reviewable_publication(tmp_path, isolated_settings):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    job = await jobs.create(design, "Una noticia de tecnología", "4:5", "c" * 48)
    for stage, payload in payloads().items():
        await jobs.submit(design, job["job_id"], stage, payload)
    service = build_publication_components(data_dir=tmp_path).service
    first = await jobs.build_publication(job["job_id"], service)
    repeated = await jobs.build_publication(job["job_id"], service)
    assert first.publication_id == repeated.publication_id
    assert first.editorial.source_video_id is None
    assert first.editorial.source_kind == "topic"
    assert service._topic_facts(first)["fact_1"]["url"] == "https://example.org/news"
    rendered = await service.render_plan(first.technical.composition_plan.plan_id)
    assert rendered.status == PostStatus.READY_FOR_REVIEW
    assert rendered.technical.slides[0].mime == "image/jpeg"
    assert rendered.editorial.review.approved_at is None
    original_research = jobs.get(job["job_id"])["outputs"]["research"]
    def change_research(section):
        section["documents"]["jobs"][job["job_id"]]["outputs"]["research"]["facts"][0]["text"] = "Dato modificado"
    await jobs.section.mutate_async(change_research)
    with pytest.raises(ImagePostError, match="investigación"):
        service._topic_facts(rendered)
    def restore_research(section):
        section["documents"]["jobs"][job["job_id"]]["outputs"]["research"] = original_research
    await jobs.section.mutate_async(restore_research)
    approved = await service.review(rendered.publication_id, rendered.revision, "approve")
    assert approved.status == PostStatus.APPROVED


def test_agent_http_flow_creates_a_jpeg(tmp_path, isolated_settings, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    components = build_publication_components(data_dir=tmp_path)
    monkeypatch.setattr(agent_image_catalog, "get_publication_components", lambda: components)
    app = FastAPI()
    app.include_router(agent_image_catalog.router, prefix="/api/v1")
    app.dependency_overrides[agent_image_catalog.require_image_agent] = lambda: None
    with TestClient(app) as client:
        response = client.post("/api/v1/agente/images/jobs", headers={"Idempotency-Key": "d" * 48}, json={
            "category_id": "node_tech", "design_id": "image-nodetech-rough",
            "topic": "Una noticia de tecnología", "format": "4:5",
        })
        assert response.status_code == 201, response.text
        job_id = response.json()["job_id"]
        for stage, payload in payloads().items():
            instructions = client.get(f"/api/v1/agente/images/jobs/{job_id}/instructions")
            assert instructions.json()["stage"] == stage
            response = client.post(f"/api/v1/agente/images/jobs/{job_id}/stages/{stage}", json=payload)
            assert response.status_code == 200, response.text
        response = client.post(f"/api/v1/agente/images/jobs/{job_id}/render")
        assert response.status_code == 202, response.text
        for _ in range(100):
            response = client.get(f"/api/v1/agente/images/jobs/{job_id}")
            result = response.json()
            if result["state"] != "rendering":
                break
            time.sleep(0.1)
        assert result["state"] == "ready_for_review", result
        asset_id = result["assets"][0]["asset_id"]
        image = client.get(f"/api/v1/agente/images/jobs/{job_id}/assets/{asset_id}")
        assert image.status_code == 200
        assert image.content.startswith(b"\xff\xd8")
        assert client.get(f"/api/v1/agente/images/jobs/{job_id}/assets/not-an-asset").status_code == 404


def test_failed_render_reports_actionable_overflow(monkeypatch):
    from types import SimpleNamespace

    design = list_image_designs(DESIGNS, "node_tech")[0]
    record = SimpleNamespace(
        status=PostStatus.FAILED, post_id="img_test", revision=1,
        technical=SimpleNamespace(slides=[]),
    )
    service = SimpleNamespace(get_trace=lambda _: {"events": [{
        "step": "render_qc", "status": "failed",
        "qc": {"overflow": True, "overflow_blocks": ["stat", "/private/path"]},
    }]})
    monkeypatch.setattr(agent_image_catalog, "_job_record", lambda _: record)
    monkeypatch.setattr(agent_image_catalog, "get_publication_components", lambda: SimpleNamespace(service=service))
    job = {"job_id": "ijob_test", "topic": "Una noticia", "format": "4:5", "revision": 1,
           "outputs": {stage: {} for stage in payloads()}, "publication_id": "pub_test"}
    result = agent_image_catalog._public_job(job, design)
    assert result["failure"]["code"] == "TEXT_OVERFLOW"
    assert result["failure"]["blocks"] == ["stat"]
    assert result["next_tool"] == "v2_create_image_post"
