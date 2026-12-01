import hashlib
import io
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from src.adapters.data.publication_factory import build_publication_components
from src.config.settings import settings
from src.core.image_posts.agent_jobs import ImageAgentJobs, ImageJobError, _digest, design_fingerprint
from src.core.image_posts.designs import list_image_designs
from src.core.image_posts.models import PostStatus
from src.presentation.api.routers import agent_image_catalog

DESIGNS = Path(__file__).resolve().parents[3] / "src/designs"


def payloads():
    return {
        "research": {"facts": [{"id": "fact_1", "text": "El fabricante anunció el regreso de su director.",
                                 "source_name": "Fuente de prueba", "url": "https://example.org/news",
                                 "locator": "Comunicado"}]},
        "copy": {"slides": [{"headline": f"Noticia, parte {word}",
                              "body": "La vuelta abrió dudas sobre la independencia del consejo, informó Associated Press.",
                              "fact_ids": ["fact_1"]} for word in ("uno", "dos", "tres", "cuatro", "cinco")]},
        "media": {"queries": ["director tecnología"]},
        "slides": {"slides": [{"layout": "photo_full", "media_index": 0} for _ in range(4)] +
                              [{"layout": "hero_text", "media_index": None}]},
        "publication": {"title": "El regreso del director", "facebook_caption": "Regresa el director.",
                        "instagram_caption": "Regresa el director.", "alt_texts": ["Lámina de contexto"] * 5,
                        "hashtags": ["#tecnologia"], "fact_ids": ["fact_1"]},
    }


@pytest.fixture
def isolated_settings(monkeypatch):
    monkeypatch.setattr(settings, "storage_profile_dir", None)
    monkeypatch.setattr(settings, "storage_layout_version", 1)
    monkeypatch.setattr(settings, "publication_backend", "json")
    monkeypatch.setattr(settings, "media_backend", "filesystem")
    monkeypatch.setattr(settings, "image_styles_dir", None)


@pytest.fixture
def licensed_photo(monkeypatch):
    output = io.BytesIO()
    Image.new("RGB", (1200, 1400), (90, 110, 120)).save(output, "JPEG")
    content = output.getvalue()
    digest = hashlib.sha256(content).hexdigest()

    async def fake_search(query, cache, n=3):
        cache.put_by_url("https://example.org/photo.jpg", content,
                         {"sha256": digest, "extension": ".jpg"})
        return [SimpleNamespace(sha256=digest, license="CC BY 4.0", license_url="https://creativecommons.org/licenses/by/4.0/",
                                author="Fotógrafa", source_url="https://commons.wikimedia.org/wiki/File:Jensen_huang_stanford_2026-04-30_005.jpg",
                                title="Foto de archivo", attribution="Fotógrafa · CC BY 4.0",
                                width=1200, height=1400)]

    monkeypatch.setattr("src.core.image_posts.media_sources.find_images", fake_search)


def test_single_image_fingerprint_remains_compatible():
    design = list_image_designs(DESIGNS, "node_tech")[0]
    original = _digest({"manifest": design.manifest, "skill": design.skill(), "flow_version": design.flow.version,
                        "stages": [{"id": stage.id, "depends_on": list(stage.depends_on),
                                    "instructions": design.stage_prompt(stage.id)} for stage in design.flow.stages]})
    assert design_fingerprint(design) == original
    assert design_fingerprint(design, "carousel") != original


@pytest.mark.asyncio
async def test_carousel_from_topic_keeps_sources_and_licensed_media(tmp_path, isolated_settings, licensed_photo):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    service = build_publication_components(data_dir=tmp_path).service
    job = await jobs.create(design, "Regreso del director", "4:5", "f" * 48, "carousel")
    assert (await jobs.create(design, "Regreso del director", "4:5", "f" * 48, "carousel"))["job_id"] == job["job_id"]
    for stage, payload in payloads().items():
        await jobs.submit(design, job["job_id"], stage, payload, image_cache=service.image_cache)
    media = await jobs.submit(design, job["job_id"], "media", payloads()["media"], image_cache=service.image_cache)
    assert media["outputs"]["media"]["assets"][0]["license_id"] == "CC BY 4.0"
    record = await jobs.build_publication(job["job_id"], service)
    assert record.status == PostStatus.DRAFT
    assert record.editorial.source_video_id is None and record.editorial.source_kind == "topic"
    assert record.technical.kind == "carousel"
    assert len(record.technical.composition_plan.slides) == 5
    assert record.technical.composition_plan.slides[0].media[0].author == "Fotógrafa"
    from src.core.image_posts.resources_document import write_resources_document
    resources = write_resources_document(service, record).read_text()
    assert "https://commons.wikimedia.org/wiki/" in resources and "CC BY 4.0" in resources
    assert all("https://" not in t.value for slide in record.technical.composition_plan.slides for t in slide.texts)
    assert (await jobs.build_publication(job["job_id"], service)).publication_id == record.publication_id
    rendered = await service.render_plan(record.technical.composition_plan.plan_id)
    assert rendered.status == PostStatus.READY_FOR_REVIEW
    assert len(rendered.technical.slides) == 5
    assert all(slide.mime == "image/jpeg" for slide in rendered.technical.slides)
    reviewed = await service.review(rendered.publication_id, rendered.revision, "approve")
    assert reviewed.status == PostStatus.APPROVED


@pytest.mark.asyncio
async def test_carousel_rejects_unverified_numbers_and_urls(tmp_path, isolated_settings):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    job = await jobs.create(design, "Regreso del director", "4:5", "a" * 48, "carousel")
    await jobs.submit(design, job["job_id"], "research", payloads()["research"])
    copy = payloads()["copy"]
    copy["slides"][0]["headline"] = "Regresó en 2026"
    with pytest.raises(ImageJobError, match="sin respaldo"):
        await jobs.submit(design, job["job_id"], "copy", copy)
    await jobs.submit(design, job["job_id"], "copy", payloads()["copy"])
    with pytest.raises(ImageJobError) as exc:
        await jobs.submit(design, job["job_id"], "media", {"queries": ["https://example.org/foto.jpg"]})
    assert exc.value.code == "ERR_INVALID_INPUT"


@pytest.mark.asyncio
async def test_typographic_carousel_needs_no_images(tmp_path, isolated_settings):
    design = list_image_designs(DESIGNS, "node_tech")[0]
    jobs = ImageAgentJobs(tmp_path)
    service = build_publication_components(data_dir=tmp_path).service
    job = await jobs.create(design, "Regreso del director", "4:5", "e" * 48, "carousel")
    data = payloads()
    data["media"] = {"queries": []}
    data["slides"] = {"visual_style": "tipografico", "slides": [
        {"layout": "hero_text", "media_index": None} for _ in range(5)
    ]}
    for stage, payload in data.items():
        await jobs.submit(design, job["job_id"], stage, payload, image_cache=service.image_cache)
    record = await jobs.build_publication(job["job_id"], service)
    assert all(not slide.media for slide in record.technical.composition_plan.slides)
    rendered = await service.render_plan(record.technical.composition_plan.plan_id)
    assert rendered.status == PostStatus.READY_FOR_REVIEW and len(rendered.technical.slides) == 5


@pytest.mark.parametrize("profile_version", [1, 3])
def test_carousel_http_flow_returns_five_images(tmp_path, isolated_settings, licensed_photo, monkeypatch, profile_version):
    if profile_version == 3:
        profile = tmp_path / "profile"
        profile.mkdir()
        data_dir = profile / "data"
        monkeypatch.setattr(settings, "storage_profile_dir", profile)
        monkeypatch.setattr(settings, "storage_layout_version", 3)
        monkeypatch.setattr(settings, "renders_dir", None)
        monkeypatch.setattr(settings, "render_storage_root", None)
    else:
        data_dir = tmp_path
    monkeypatch.setattr(settings, "data_dir", data_dir)
    components = build_publication_components(data_dir=data_dir)
    monkeypatch.setattr(agent_image_catalog, "get_publication_components", lambda: components)
    app = FastAPI()
    app.include_router(agent_image_catalog.router, prefix="/api/v1")
    app.dependency_overrides[agent_image_catalog.require_image_agent] = lambda: None
    with TestClient(app) as client:
        response = client.post("/api/v1/agente/images/jobs", headers={"Idempotency-Key": "c" * 48}, json={
            "category_id": "node_tech", "design_id": "image-nodetech-rough",
            "topic": "Regreso del director", "format": "4:5", "post_type": "carousel",
        })
        assert response.status_code == 201, response.text
        job_id = response.json()["job_id"]
        for stage, payload in payloads().items():
            instructions = client.get(f"/api/v1/agente/images/jobs/{job_id}/instructions").json()
            assert instructions["stage"] == stage and instructions["post_type"] == "carousel"
            response = client.post(f"/api/v1/agente/images/jobs/{job_id}/stages/{stage}", json=payload)
            assert response.status_code == 200, response.text
        response = client.post(f"/api/v1/agente/images/jobs/{job_id}/render")
        assert response.status_code == 202, response.text
        for _ in range(100):
            result = client.get(f"/api/v1/agente/images/jobs/{job_id}").json()
            if result["state"] != "rendering":
                break
            time.sleep(0.1)
        assert result["state"] == "ready_for_review", result
        assert len(result["assets"]) == 5
        for asset in result["assets"]:
            image = client.get(f"/api/v1/agente/images/jobs/{job_id}/assets/{asset['asset_id']}")
            assert image.status_code == 200 and image.content.startswith(b"\xff\xd8")
        original_revision = result["revision"]
        # A renderer change produces a new reviewable revision; repeating it is idempotent.
        monkeypatch.setattr("src.core.image_posts.render.renderer_source_hash", lambda *_: "b" * 64)
        response = client.post(f"/api/v1/agente/images/jobs/{job_id}/render")
        assert response.status_code == 202, response.text
        revised = response.json()
        assert revised["state"] == "ready_for_review" and revised["revision"] == original_revision + 1
        assert len(revised["assets"]) == 5
        repeated = client.post(f"/api/v1/agente/images/jobs/{job_id}/render")
        assert repeated.status_code == 202 and repeated.json()["revision"] == revised["revision"]
