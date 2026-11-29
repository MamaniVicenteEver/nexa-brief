import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from mcp.server.fastmcp import FastMCP

from nexa_render_mcp.gateway.backend_client import Backend
from nexa_render_mcp.security.error_mask import ApiError
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import production, v2
from nexa_render_mcp.tools.atlas_catalog import component_detail, search_components


async def call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.mark.asyncio
async def test_legacy_and_v2_catalog_tools_preserve_page_and_detail_shapes(tmp_path):
    page = {
        "job_id": "internal-123", "diseno": "atlas-en-movimiento", "estilo": "v4-atlas",
        "estilo_revision": "r1", "formatos": ["9x16", "16x9"], "total": 1,
        "offset": 0, "limit": 24, "siguiente_offset": None,
        "piezas": [{"tipo": "army.advance", "familia": "army", "para_que": "Advance map unit"}],
    }
    detail = {
        "job_id": "internal-123", "diseno": "atlas-en-movimiento", "estilo": "v4-atlas",
        "estilo_revision": "r1", "formatos": ["9x16", "16x9"], "tipo": "army.advance",
        "contratos_por_formato": {
            fmt: {"tipo": "army.advance", "familia": "army", "para_que": "Advance map unit",
                  "campos": {"medio_id": {"tipo": "media-id", "requerido": True,
                                             "descripcion": "ID de imagen aceptada en la etapa de medios."},
                             "zoom": {"tipo": "number", "min": 1, "max": 10}}}
            for fmt in ("9x16", "16x9")
        },
    }
    async def backend(method, path, body=None, params=None):
        if path.endswith("/catalogo-piezas/army.advance"):
            return detail
        assert method == "GET"
        return page

    api = SimpleNamespace(json=AsyncMock(side_effect=backend))
    store = Store(tmp_path / "mcp.db")
    job_id = store.new_job("owner", "internal-123")
    ctx = SimpleNamespace(user=lambda _: "owner", store=store, backend=api)
    mcp = FastMCP("test")
    production.register(mcp, ctx)
    v2.register(mcp, ctx)

    legacy_page = await call(mcp, "buscar_componentes_atlas", {"job_id": job_id, "query": "advance",
                                                                   "familia": "army", "offset": 0, "limit": 24})
    assert legacy_page["job_id"] == job_id
    assert legacy_page["piezas"][0]["tipo"] == "army.advance"
    assert "internal-123" not in str(legacy_page)
    assert api.json.await_args.kwargs["params"] == {
        "query": "advance", "familia": "army", "offset": 0, "limit": 24,
    }

    english_page = await call(mcp, "v2_search_atlas_components", {"job_id": job_id, "query": "advance",
                                                                    "family": "army"})
    assert english_page["components"] == [{"type": "army.advance", "family": "army", "purpose": "Advance map unit"}]
    assert english_page["formats"] == ["9x16", "16x9"]
    assert english_page["style_revision"] == "r1"
    assert "backend_extensions" not in english_page

    legacy_detail = await call(mcp, "consultar_componente_atlas", {"job_id": job_id, "tipo": "army.advance"})
    assert set(legacy_detail["contratos_por_formato"]) == {"9x16", "16x9"}
    english_detail = await call(mcp, "v2_get_atlas_component", {"job_id": job_id,
                                                                 "component_type": "army.advance"})
    contract = english_detail["contracts_by_format"]["9x16"]
    assert contract["fields"]["medio_id"] == {
        "type": "media-id", "required": True, "description": "ID de imagen aceptada en la etapa de medios.",
    }
    assert contract["fields"]["zoom"] == {"type": "number", "min": 1, "max": 10}


@pytest.mark.asyncio
async def test_catalog_tools_enforce_owner_and_internal_route_segment_safety(tmp_path):
    store = Store(tmp_path / "mcp.db")
    owned_job = store.new_job("owner", "internal-123")
    bad_route_job = store.new_job("owner", "../private")
    api = SimpleNamespace(json=AsyncMock(return_value={}))
    ctx = SimpleNamespace(user=lambda _: "other", store=store, backend=api)

    with pytest.raises(ApiError) as not_owner:
        await search_components(ctx, owned_job, query=None, family=None, offset=0, limit=24)
    assert not_owner.value.code == "ERR_NOT_FOUND"

    ctx.user = lambda _: "owner"
    with pytest.raises(ApiError) as unsafe_id:
        await search_components(ctx, bad_route_job, query=None, family=None, offset=0, limit=24)
    assert unsafe_id.value.code == "ERR_NOT_FOUND"
    assert api.json.await_count == 0


def test_backend_allowlist_accepts_only_job_catalog_paths_and_safe_params(tmp_path):
    backend = object.__new__(Backend)

    backend._check("GET", "/jobs/internal-123/catalogo-piezas", {"query": "army", "offset": 0, "limit": 24})
    backend._check("GET", "/jobs/internal-123/catalogo-piezas/army.advance")
    for path in (
        "/jobs/../private", "/jobs/internal-123/catalogo-piezas/%2fetc", "/jobs/internal-123?next=/private",
        "/jobs/internal-123/catalogo-piezas/army.advance/extra", "/jobs/internal-123/internal-path",
    ):
        with pytest.raises(ApiError) as rejected:
            backend._check("GET", path)
        assert rejected.value.code == "ERR_FORBIDDEN"
    with pytest.raises(ApiError):
        backend._check("GET", "/jobs/internal-123/catalogo-piezas", {"next": "/private"})


def test_v2_keeps_component_parameter_ids_verbatim():
    from nexa_render_mcp.tools.v2 import _translate_component_contract
    result = _translate_component_contract({'campos': {'medio_id': {'tipo': 'string'}}})
    assert 'medio_id' in result['fields']
    assert 'media_id' not in result['fields']
