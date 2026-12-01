import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from src.core.agente import unified_catalog
from src.presentation.api.routers import agente, agent_image_catalog


def test_language_capabilities_require_declared_package(tmp_path, monkeypatch):
    package = SimpleNamespace(manifest={"localization_dir": "localization"})
    monkeypatch.setattr(unified_catalog, "packages", lambda path: {"rough": package})
    monkeypatch.setattr(unified_catalog, "localization_dir", lambda *args: tmp_path)
    markets = tmp_path / "identity" / "markets"
    markets.mkdir(parents=True)
    (tmp_path / "flow.json").write_text(json.dumps({"locales": ["en-US", "pt-BR"]}))
    (markets / "es-419.json").write_text('{}')
    for loc in ["en-US", "pt-BR"]:
        (markets / f"{loc}.json").write_text(json.dumps({"market": loc, "status": "draft"}))
    result = unified_catalog.add_video_languages({"categorias": [{"disenos": [{"id": "rough"}, {"id": "other"}]}]}, Path('/tmp'))
    first, other = result["categorias"][0]["disenos"]
    assert first["languages"]["original"] == "es-419"
    assert [(item["locale"], item["status"]) for item in first["languages"]["editions"]] == [("en-US", "draft"), ("pt-BR", "draft")]
    assert other["languages"]["status"] == "not_declared" and other["languages"]["original"] is None


def test_unified_route_filters_sources(monkeypatch):
    monkeypatch.setattr(agente, "list_catalog", AsyncMock(return_value={"categorias": []}))
    monkeypatch.setattr(unified_catalog, "add_video_languages", lambda catalog, templates: catalog)
    monkeypatch.setattr(agent_image_catalog, "image_catalog", lambda: {"categories": []})
    app = FastAPI()
    app.include_router(agente.router, prefix="/api/v1")
    app.dependency_overrides[agente.require_agent] = lambda: None
    with TestClient(app) as client:
        data = client.get("/api/v1/agente/catalog-unified").json()
        assert set(data) == {"video", "image_post"}
        assert set(client.get("/api/v1/agente/catalog-unified?content_type=image_post").json()) == {"image_post"}
        assert client.get("/api/v1/agente/catalog-unified?content_type=bad").status_code == 422


def test_carousel_styles_belong_to_the_design(tmp_path):
    path = tmp_path / "carousel_styles.json"
    styles = [{"id": "fotografico", "name": "Rough Editorial", "default": True, "description": "Foto"},
              {"id": "tipografico", "name": "Rough Tipográfico", "default": False, "description": "Texto"}]
    path.write_text(json.dumps({"styles": styles}))
    assert agent_image_catalog._carousel_styles(tmp_path) == styles
    styles[1]["default"] = True
    path.write_text(json.dumps({"styles": styles}))
    with pytest.raises(ValueError):
        agent_image_catalog._carousel_styles(tmp_path)
