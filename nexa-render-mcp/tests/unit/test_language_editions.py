import json
from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import v2
from nexa_render_mcp.gateway.backend_client import Backend
from nexa_render_mcp.security.error_mask import ApiError


async def call(server, name, arguments):
    result = await server.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


@pytest.mark.asyncio
async def test_language_tools_only_access_own_original_and_never_expose_internal_id(tmp_path):
    store = Store(tmp_path / 'mcp.db')
    own = store.new_job('alice', 'private-backend-id')
    other = store.new_job('bob', 'other-backend-id')
    calls = []
    async def backend(method, path, body=None):
        calls.append((method, path, body))
        return {'locale': 'en-US', 'status': 'generating', 'next_action': 'wait'}
    ctx = SimpleNamespace(user=lambda _: 'alice', store=store, backend=SimpleNamespace(json=backend))
    server = FastMCP('language-test')
    v2.register(server, ctx)
    result = await call(server, 'v2_create_language_edition', {'job_id': own, 'locale': 'en-US'})
    assert result['job_id'] == own and result['status'] == 'generating'
    assert 'private-backend-id' not in json.dumps(result)
    assert calls == [('POST', '/jobs/private-backend-id/localizaciones/en-US', {})]
    result = await call(server, 'v2_get_language_edition', {'job_id': own, 'locale': 'pt-BR'})
    assert calls[-1][:2] == ('GET', '/jobs/private-backend-id/localizaciones/pt-BR')
    with pytest.raises(ToolError):
        await server.call_tool('v2_create_language_edition', {'job_id': other, 'locale': 'en-US'})
    assert len(calls) == 2


def test_backend_allowlist_rejects_paths_outside_exact_language_contract():
    backend = object.__new__(Backend)
    for method in ('GET', 'POST'):
        backend._check(method, '/jobs/abc/localizaciones/en-US')
        backend._check(method, '/jobs/abc/localizaciones/pt-BR')
    for path in ('/jobs/abc/localizaciones/es-419', '/jobs/abc/localizaciones/../../foo',
                 '/jobs/abc/localizaciones/en-US/approve', '/jobs/abc/localizaciones/en-US?x=1'):
        with pytest.raises(ApiError):
            backend._check('POST', path)


@pytest.mark.asyncio
async def test_external_editorial_is_owned_and_delivered_without_internal_agent(tmp_path):
    store = Store(tmp_path / 'mcp.db')
    own = store.new_job('alice', 'private-backend-id')
    other = store.new_job('bob', 'other-backend-id')
    calls = []

    async def backend(method, path, body=None):
        calls.append((method, path, body))
        return {'locale': 'en-US', 'source_hash': 'abc'} if method == 'GET' else {'accepted': True}

    ctx = SimpleNamespace(user=lambda _: 'alice', store=store, backend=SimpleNamespace(json=backend))
    server = FastMCP('language-test')
    v2.register(server, ctx)
    context = await call(server, 'v2_get_language_context', {'job_id': own, 'locale': 'en-US'})
    assert context['source_hash'] == 'abc'
    payload = {'locale': 'en-US', 'segments': []}
    result = await call(server, 'v2_submit_language_edition', {
        'job_id': own, 'locale': 'en-US', 'source_revision': 'rev', 'source_hash': 'abc', 'output': payload,
    })
    assert result['accepted']
    assert calls == [
        ('GET', '/jobs/private-backend-id/localizaciones/en-US/contexto', None),
        ('POST', '/jobs/private-backend-id/localizaciones/en-US/entrega',
         {'source_revision': 'rev', 'source_hash': 'abc', 'output': payload}),
    ]
    assert 'private-backend-id' not in json.dumps(result)
    with pytest.raises(ToolError):
        await server.call_tool('v2_get_language_context', {'job_id': other, 'locale': 'pt-BR'})
    assert len(calls) == 2


def test_external_editorial_allowlist_limits_method_and_locale():
    backend = object.__new__(Backend)
    for locale in ('en-US', 'pt-BR'):
        backend._check('GET', f'/jobs/abc/localizaciones/{locale}/contexto')
        backend._check('POST', f'/jobs/abc/localizaciones/{locale}/entrega')
    for method, path in (
        ('POST', '/jobs/abc/localizaciones/en-US/contexto'),
        ('GET', '/jobs/abc/localizaciones/en-US/entrega'),
        ('GET', '/jobs/abc/localizaciones/es-419/contexto'),
        ('POST', '/jobs/abc/localizaciones/en-US/entrega/other'),
    ):
        with pytest.raises(ApiError):
            backend._check(method, path)


@pytest.mark.asyncio
async def test_find_videos_searches_only_owned_jobs_and_hides_private_keys(tmp_path):
    store = Store(tmp_path / 'mcp.db')
    own = store.new_job('alice', 'private-alice')
    store.new_job('alice', 'private-draft')
    store.new_job('bob', 'private-bob')
    calls = []

    async def backend(method, path, body=None):
        calls.append(path)
        if path == '/catalogo':
            return {'categorias': [{'id': 'node_tech', 'nombre': 'NodeTech', 'disenos': [{'id': 'rough', 'nombre': 'Prototipo'}]}]}
        if path.endswith('/localizaciones/en-US'):
            return {'status': 'needs_review'}
        if path.endswith('/localizaciones/pt-BR'):
            return {'status': 'missing'}
        if path == '/jobs/private-draft/resultado':
            return {'estado': 'needs_review', 'listo_para_grabar': False, 'titulo': 'Un código QR en revisión'}
        assert path == '/jobs/private-alice/resultado'
        return {'estado': 'completed', 'listo_para_grabar': True,
                'titulo': 'Cómo funciona un código QR', '_category_key': 'node_tech', '_design_key': 'rough'}

    ctx = SimpleNamespace(user=lambda _: 'alice', store=store, backend=SimpleNamespace(json=backend))
    server = FastMCP('language-test')
    v2.register(server, ctx)
    result = await call(server, 'v2_find_videos', {'query': 'qr'})
    assert [v['job_id'] for v in result['videos']] == [own]
    assert result['videos'][0]['category']['name'] == 'NodeTech'
    assert result['videos'][0]['design']['name'] == 'Prototipo'
    assert result['videos'][0]['languages'] == [
        {'locale': 'es-419', 'status': 'ready'}, {'locale': 'en-US', 'status': 'needs_review'},
        {'locale': 'pt-BR', 'status': 'missing'},
    ]
    assert 'private-' not in json.dumps(result)
    assert all('private-bob' not in path for path in calls)
    assert all(not path.startswith('/jobs/private-draft/localizaciones/') for path in calls)
    result = await call(server, 'v2_find_videos', {'query': own})
    assert result['videos'][0]['job_id'] == own
    result = await call(server, 'v2_find_videos', {'query': 'unmatched'})
    assert result['videos'] == []
