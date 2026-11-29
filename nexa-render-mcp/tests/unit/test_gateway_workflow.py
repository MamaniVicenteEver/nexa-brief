"""Checks the wire boundary across the MCP tools and the existing backend API."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from mcp.server.fastmcp import FastMCP
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import catalog, production


async def call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.mark.asyncio
async def test_catalog_style_create_and_media_round_trip(tmp_path):
    backend_catalog = {'categorias': [{'id': 'node_atlas', 'nombre': 'NodeAtlas', 'disenos': [{
        'id': 'atlas-en-movimiento', 'nombre': 'Atlas', 'descripcion': 'Mapas', 'formato': '16:9',
        'requiere_personaje': False, 'personajes': [], 'estilo_predeterminado': 'v4-atlas',
        'estilos': [{'id': 'v4-atlas', 'nombre': 'V4 Atlas', 'descripcion': 'Mapa'}],
        'voz_predeterminada': 'Orus', 'voces': [{'id': 'Orus', 'nombre': 'Orus'}, {'id': 'Sulafat', 'nombre': 'Sulafat'}],
    }]}], 'duraciones': {}}
    async def backend(method, path, body=None, *, idempotency_key=None):
        if path == '/capabilities': return {'idempotent_creation': 1}
        if path == '/catalogo': return backend_catalog
        if path == '/jobs': return {'job_id': 'internal-123', 'estado': 'needs_input'}
        if path == '/jobs/internal-123/instrucciones':
            return {'estado': 'needs_input', '_design_key': 'atlas-en-movimiento'}
        if path == '/jobs/internal-123/medios': return {'estado': 'needs_input'}
        if path == '/jobs/internal-123/investigacion': return {'estado': 'needs_input'}
        if path == '/jobs/internal-123/guion': return {'estado': 'needs_input'}
        if path == '/jobs/internal-123/escenas': return {'estado': 'processing'}
        raise AssertionError(path)
    api = SimpleNamespace(json=AsyncMock(side_effect=backend))
    ctx = SimpleNamespace(user=lambda _: 'owner', store=Store(tmp_path / 'mcp.db'), backend=api,
                          settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0))
    mcp = FastMCP('test')
    catalog.register(mcp, ctx)
    production.register(mcp, ctx)
    categories = await call(mcp, 'listar_categorias', {})
    category_id = categories['categorias'][0]['categoria_id']
    designs = await call(mcp, 'listar_disenos', {'categoria_id': category_id})
    design = designs['disenos'][0]
    assert design['estilo_predeterminado'] == 'v4-atlas'
    assert design['estilos'][0]['id'] == 'v4-atlas'
    assert design['voz_predeterminada'] == 'Orus'
    assert [voice['id'] for voice in design['voces']] == ['Orus', 'Sulafat']
    created = await call(mcp, 'crear_video', {'categoria_id': category_id,
        'diseno_id': design['diseno_id'], 'tema': 'Ejemplo sobre mapas', 'estilo': 'v4-atlas', 'voz': 'Sulafat'})
    assert created['job_id'].startswith('job_')
    assert 'internal-123' not in str(created)
    assert api.json.await_args.args[2]['estilo'] == 'v4-atlas'
    assert api.json.await_args.args[2]['voz'] == 'Sulafat'
    instructions = await call(mcp, 'ver_instrucciones', {'job_id': created['job_id']})
    assert '_design_key' not in instructions
    await call(mcp, 'entregar_investigacion', {'job_id': created['job_id'], 'markdown': 'a' * 600,
        'fuentes': [{'titulo': f'Fuente {i}', 'url': f'https://example.com/{i}'} for i in range(3)]})
    assert api.json.await_args.args[2]['fuentes'][0]['titulo'] == 'Fuente 0'
    await call(mcp, 'entregar_guion', {'job_id': created['job_id'], 'segmentos': [
        {'id': f's{i:02}', 'text': 'Texto suficientemente largo para validación.'} for i in range(1, 4)]})
    assert api.json.await_args.args[2]['segmentos'][0]['id'] == 's01'
    await call(mcp, 'entregar_medios', {'job_id': created['job_id'], 'imagenes': [{
        'id': 'foto-1', 'url': 'https://example.com/foto.jpg', 'muestra': 'Un mapa regional',
        'licencia': 'licencia libre', 'credito': 'Autor ejemplo',
    }]})
    payload = api.json.await_args.args[2]['imagenes'][0]
    assert payload['muestra'] == 'Un mapa regional'
    assert payload['licencia'] == 'licencia libre'
    assert payload['credito'] == 'Autor ejemplo'
    assert 'subject' not in payload
    await call(mcp, 'entregar_escenas', {'job_id': created['job_id'], 'escenas': {'segmentos': []}})
    assert api.json.await_args.args[2] == {'segmentos': []}


def test_legacy_tools_keep_unstructured_response_contract():
    mcp = FastMCP('test')
    catalog.register(mcp, None)
    production.register(mcp, None)
    assert all(tool.output_schema is None for tool in mcp._tool_manager.list_tools())
