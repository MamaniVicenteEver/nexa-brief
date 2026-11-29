from collections import Counter
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.agente.designs import atlas_en_movimiento
from src.presentation.api.routers import agente


def _entry(name, summary):
    return {
        "id": name,
        "name": name,
        "kind": "component",
        "summary": summary,
        "data": {"native_name": name},
        "params": {
            "title": {"type": "string", "required": True, "description": "Visible label"},
            "src": {"type": "image", "description": "assets/example.jpg"},
            "id": {"type": "string", "default": "demo-only"},
        },
    }


class _Service:
    def __init__(self, revision="rev-1"):
        self.revision = revision
        self.catalog_calls = Counter()

    def styles(self, design):
        assert design == "atlas-en-movimiento"
        return {"styles": [{"id": "v4-atlas"}]}

    def style(self, design, style_id, formato):
        assert (design, style_id) == ("atlas-en-movimiento", "v4-atlas")
        return {"revision": self.revision}

    def catalog(self, design, style_id, formato):
        self.catalog_calls[formato] += 1
        names = ["army.advance", "label.place", "map.pin"]
        names.append("portrait.only" if formato == "9x16" else "wide.only")
        return {
            "design_id": design,
            "estilo": style_id,
            "estilo_revision": self.revision,
            "entries": [_entry(name, f"Public summary for {name}") for name in names],
        }


class _Producer:
    def __init__(self, record):
        self.record = record

    def get(self, production_id):
        return self.record if self.record["production_id"] == production_id else None


def _client(monkeypatch, record, service):
    producer = _Producer(record)
    monkeypatch.setattr(agente, "get_producer", lambda: producer)
    monkeypatch.setattr(atlas_en_movimiento, "_service", lambda: service)
    app = FastAPI()
    app.include_router(agente.router, prefix="/api/v1")
    app.dependency_overrides[agente.require_agente] = lambda: None
    return TestClient(app)


def _record(**changes):
    record = {
        "production_id": "internal-123",
        "origin": "agente",
        "design": "atlas-en-movimiento",
        "estilo": "v4-atlas",
        "style_revision": "rev-1",
        "agente_stage": "escenas",
        "agente_wait": "input",
    }
    record.update(changes)
    return record


def test_catalog_page_intersects_formats_and_uses_one_catalog_read_each(monkeypatch):
    service = _Service()
    client = _client(monkeypatch, _record(), service)

    response = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas?offset=1&limit=1")

    assert response.status_code == 200
    body = response.json()
    assert body["formatos"] == ["9x16", "16x9"]
    assert body["total"] == 3
    assert body["piezas"] == [{"tipo": "label.place", "familia": "label", "para_que": "Public summary for label.place"}]
    assert service.catalog_calls == {"9x16": 1, "16x9": 1}
    serialized = response.text
    assert "native_name" not in serialized
    assert "assets/" not in serialized
    assert "demo-only" not in serialized


def test_component_detail_returns_public_contracts_for_both_formats(monkeypatch):
    service = _Service()
    client = _client(monkeypatch, _record(), service)

    response = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas/army.advance")

    assert response.status_code == 200
    body = response.json()
    assert body["tipo"] == "army.advance"
    assert set(body["contratos_por_formato"]) == {"9x16", "16x9"}
    piece = body["contratos_por_formato"]["9x16"]
    assert piece["campos"]["title"] == {
        "tipo": "string", "requerido": True, "descripcion": "Visible label",
    }
    assert piece["campos"]["medio_id"]["tipo"] == "media-id"
    assert "id" not in piece["campos"]
    assert "data" not in response.text


@pytest.mark.parametrize(
    ("record", "expected_status", "expected_code"),
    [
        (_record(origin="other"), 404, "ERR_NOT_FOUND"),
        (_record(agente_stage="guion"), 409, "ERR_WRONG_STAGE"),
        (_record(agente_wait="running"), 409, "ERR_WRONG_STAGE"),
        (_record(design="otro-diseno"), 404, "ERR_NOT_FOUND"),
    ],
)
def test_catalog_reads_require_owned_atlas_scene_input(monkeypatch, record, expected_status, expected_code):
    client = _client(monkeypatch, record, _Service())

    response = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas")

    assert response.status_code == expected_status
    assert response.json()["detail"]["codigo"] == expected_code


def test_catalog_read_rejects_stale_style_revision_and_noncanonical_type(monkeypatch):
    service = _Service(revision="rev-2")
    client = _client(monkeypatch, _record(), service)

    stale = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas")
    valid_client = _client(monkeypatch, _record(), _Service())
    missing = valid_client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas/not-a-canonical-alias")

    assert stale.status_code == 422
    assert stale.json()["detail"]["campos"][0]["campo"] == "estilo"
    assert "select the style again" in stale.json()["detail"]["campos"][0]["problema"]
    assert missing.status_code == 422
    assert missing.json()["detail"]["campos"][0]["campo"] == "tipo"


def test_catalog_page_limits_are_enforced(monkeypatch):
    client = _client(monkeypatch, _record(), _Service())

    too_long_query = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas", params={"query": "x" * 101})
    invalid_page_size = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas", params={"limit": 51})
    negative_offset = client.get("/api/v1/agente/jobs/internal-123/catalogo-piezas", params={"offset": -1})

    assert too_long_query.status_code == 422
    assert invalid_page_size.status_code == 422
    assert negative_offset.status_code == 422
