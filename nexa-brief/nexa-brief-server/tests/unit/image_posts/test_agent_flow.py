import json
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from src.core.image_posts.agent_flow import load_image_flow, load_stage_prompt
from src.core.image_posts.designs import list_image_designs
from src.presentation.api.image_post_access import ImageSession
from src.presentation.api.routers.image_posts import image_design_stage, list_designs
from src.presentation.api.routers.agent_image_catalog import image_catalog, require_image_agent, router as agent_catalog_router


PACKAGE = Path(__file__).resolve().parents[3] / "src/designs/nodetech_img/rough"


def test_rough_flow_can_be_loaded_in_dependency_order():
    flow = load_image_flow(PACKAGE)
    completed = set()
    for stage in flow.stages:
        assert flow.next_stage(completed) == stage
        assert load_stage_prompt(PACKAGE, stage)
        completed.add(stage.id)
    assert flow.next_stage(completed) is None


def test_completed_stage_requires_its_dependencies():
    flow = load_image_flow(PACKAGE)
    with pytest.raises(ValueError, match="dependencias pendientes"):
        flow.next_stage({"slides"})


def test_flow_rejects_prompt_paths_and_forward_dependencies(tmp_path):
    flow_dir = tmp_path / "agent-flow"
    flow_dir.mkdir()
    path = flow_dir / "flow.json"
    for stage in (
        {"id": "research", "prompt": "../secret.md", "depends_on": []},
        {"id": "research", "prompt": "research.md", "depends_on": ["copy"]},
    ):
        path.write_text(json.dumps({"version": 1, "stages": [stage]}))
        with pytest.raises(ValueError):
            load_image_flow(tmp_path)


def test_prompt_loader_rejects_symlinks(tmp_path):
    flow = load_image_flow(PACKAGE)
    prompts = tmp_path / "agent-flow" / "prompts"
    prompts.mkdir(parents=True)
    (prompts / "research.md").symlink_to(PACKAGE / "SKILL.md")
    with pytest.raises(ValueError, match="Ruta de prompt"):
        load_stage_prompt(tmp_path, flow.stage("research"))


def test_catalog_lists_rough_as_an_image_design():
    designs = list_image_designs(PACKAGE.parents[1], "node_tech")
    assert len(designs) == 1
    assert designs[0].manifest["id"] == "image-nodetech-rough"
    assert designs[0].manifest["content_kind"] == "image_post"
    assert designs[0].stage_prompt("research")
    assert list_image_designs(PACKAGE.parents[1], "node_history") == []


@pytest.mark.asyncio
async def test_design_api_respects_category_access(monkeypatch):
    import src.presentation.api.image_post_access as access

    monkeypatch.setattr(access, "allowed_categories", lambda identity, data_dir=None: {"node_history"})
    admin = ImageSession(email="admin@example.org", role="admin")
    editor = ImageSession(email="editor@example.org", role="editor")
    result = await list_designs("node_tech", admin)
    assert result["designs"][0]["id"] == "image-nodetech-rough"
    stage = await image_design_stage("image-nodetech-rough", "copy", admin)
    assert stage["depends_on"] == ["research"]
    with pytest.raises(HTTPException) as exc:
        await image_design_stage("image-nodetech-rough", "copy", editor)
    assert exc.value.status_code == 403


def test_agent_image_catalog_exposes_rough_without_local_paths():
    catalog = image_catalog()
    category = next(item for item in catalog["categories"] if item["id"] == "node_tech")
    assert category["designs"][0]["id"] == "image-nodetech-rough"
    assert "root" not in category["designs"][0]


def test_agent_catalog_http_route():
    app = FastAPI()
    app.include_router(agent_catalog_router, prefix="/api/v1")
    app.dependency_overrides[require_image_agent] = lambda: None
    response = TestClient(app).get("/api/v1/agente/images/catalog")
    assert response.status_code == 200
    assert any(row["id"] == "node_tech" for row in response.json()["categories"])
    response = TestClient(app).get(
        "/api/v1/agente/images/designs/image-nodetech-rough/stages/research"
    )
    assert response.status_code == 200
    assert "fuentes" in response.json()["instructions"]
    response = TestClient(app).get(
        "/api/v1/agente/images/designs/image-nodetech-rough/stages/nonexistent"
    )
    assert response.status_code == 404
