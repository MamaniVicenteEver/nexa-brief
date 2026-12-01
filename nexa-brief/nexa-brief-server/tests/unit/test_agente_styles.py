from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.core.agente import flow
from src.presentation.api.routers import agente


def test_styles_are_opt_in_and_only_public_fields_are_returned():
    assert agente._styles(SimpleNamespace()) == {"styles": [], "default": None}
    module = SimpleNamespace(styles=lambda: {
        "default": "v4-atlas", "styles": [{"id": "v4-atlas", "name": "Atlas", "idea": "Maps", "private": "internal"}]
    })
    assert agente._styles(module) == {
        "default": "v4-atlas", "styles": [{"id": "v4-atlas", "nombre": "Atlas", "descripcion": "Maps"}]
    }


@pytest.mark.asyncio
async def test_selected_style_is_forwarded_but_old_adapters_remain_compatible(monkeypatch):
    create = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(flow, "adapter", lambda _record: SimpleNamespace(create=create))
    args = dict(category="node_atlas", design="demo", topic="topic", description="", minutes=5,
                short=False, character=None)
    await flow.create(object(), **args)
    assert "style" not in create.await_args.kwargs
    await flow.create(object(), **args, style="v4-atlas")
    assert create.await_args.kwargs["style"] == "v4-atlas"
    await flow.create(object(), **args, voice="Sulafat")
    assert create.await_args.kwargs["voice"] == "Sulafat"


@pytest.mark.asyncio
async def test_create_rejects_unknown_style_before_admission(monkeypatch):
    from fastapi import HTTPException
    design = {"id": "demo", "requiere_personaje": False}
    monkeypatch.setattr(agente.catalog, "find", lambda *_: ({}, design))
    module = SimpleNamespace(plan_request=lambda minutes: (minutes, False, []),
                             styles=lambda: {"styles": [{"id": "classic"}], "default": "classic"})
    monkeypatch.setattr(agente.design_adapters, "optional", lambda _id: module)
    body = agente.JobRequest(categoria="node_atlas", diseno="demo", tema="Tema válido", estilo="missing")
    with pytest.raises(HTTPException) as error:
        await agente.crear(body)
    assert error.value.status_code == 422
    assert error.value.detail["campos"][0]["campo"] == "estilo"


def test_real_news_styles_are_exposed_from_showcase():
    from src.core.agente.designs import noticiero
    styles = agente._styles(noticiero)
    assert {row['id'] for row in styles['styles']} >= {'original', 'dynamic-news'}
    assert styles['default'] == 'original'


@pytest.mark.asyncio
async def test_create_forwards_valid_style_to_common_flow(monkeypatch):
    design = {'id': 'demo', 'requiere_personaje': False}
    monkeypatch.setattr(agente.catalog, 'find', lambda *_: ({}, design))
    module = SimpleNamespace(plan_request=lambda minutes: (minutes, False, []),
                             styles=lambda: {'styles': [{'id': 'classic'}], 'default': 'classic'})
    monkeypatch.setattr(agente.design_adapters, 'optional', lambda _id: module)
    producer = SimpleNamespace(recover_interrupted=AsyncMock())
    monkeypatch.setattr(agente, 'get_producer', lambda: producer)
    create = AsyncMock(return_value={'production_id': 'job1'})
    monkeypatch.setattr(agente.flow, 'create', create)
    monkeypatch.setattr(agente.flow, 'brief', lambda *_: {})
    body = agente.JobRequest(categoria='node_atlas', diseno='demo', tema='Tema válido', estilo='classic')
    await agente.crear(body)
    assert create.await_args.kwargs['style'] == 'classic'


@pytest.mark.asyncio
async def test_design_opt_in_uses_strict_review_and_rejects_empty_frames(monkeypatch, tmp_path):
    import io
    import json
    from PIL import Image
    from src.core.agente import review
    from src.core.agente import flow as common_flow
    (tmp_path / 'manifest.json').write_text(json.dumps({'duration_seconds': 20}))
    rec = {'design': 'atlas-demo'}
    producer = SimpleNamespace(get=lambda _: rec)
    monkeypatch.setattr(common_flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(common_flow, 'adapter', lambda _: SimpleNamespace(STRICT_REVIEW=True))
    data = io.BytesIO()
    Image.new('RGB', (32, 18), 'black').save(data, format='PNG')
    async def fake_inspect(_root, times, prepare=None, *, strict=False):
        assert strict is True
        return {t: data.getvalue() for t in times}, []
    monkeypatch.setattr(review, 'inspect_video', fake_inspect)
    fail = AsyncMock()
    monkeypatch.setattr(review, '_mark_review_failed', fail)
    await review._review_production(producer, 'job')
    assert 'empty frame' in fail.await_args.args[2]


def test_voices_are_distinct_from_characters_and_opt_in():
    assert agente._voices(SimpleNamespace()) == {'voices': [], 'default': None}
    module = SimpleNamespace(voices=lambda: {'default': 'Orus', 'voices': [
        {'id': 'Orus', 'name': 'Orus'}, {'id': 'Sulafat', 'name': 'Sulafat'}]})
    assert [row['id'] for row in agente._voices(module)['voices']] == ['Orus', 'Sulafat']


@pytest.mark.asyncio
async def test_create_rejects_unavailable_voice(monkeypatch):
    from fastapi import HTTPException
    design = {'id': 'demo', 'requiere_personaje': False}
    monkeypatch.setattr(agente.catalog, 'find', lambda *_: ({}, design))
    module = SimpleNamespace(plan_request=lambda minutes: (minutes, False, []),
                             voices=lambda: {'voices': [{'id': 'Orus'}], 'default': 'Orus'})
    monkeypatch.setattr(agente.design_adapters, 'optional', lambda _id: module)
    body = agente.JobRequest(categoria='node_atlas', diseno='demo', tema='Tema válido', voz='Invalid')
    with pytest.raises(HTTPException) as error:
        await agente.crear(body)
    assert error.value.status_code == 422
    assert error.value.detail['campos'][0]['campo'] == 'voz'


@pytest.mark.asyncio
async def test_create_forwards_declared_voice(monkeypatch):
    design = {'id': 'demo', 'requiere_personaje': False}
    monkeypatch.setattr(agente.catalog, 'find', lambda *_: ({}, design))
    module = SimpleNamespace(plan_request=lambda minutes: (minutes, False, []),
                             voices=lambda: {'voices': [{'id': 'Orus'}, {'id': 'Sulafat'}], 'default': 'Orus'})
    monkeypatch.setattr(agente.design_adapters, 'optional', lambda _id: module)
    monkeypatch.setattr(agente, 'get_producer', lambda: SimpleNamespace(recover_interrupted=AsyncMock()))
    create = AsyncMock(return_value={'production_id': 'job1'})
    monkeypatch.setattr(agente.flow, 'create', create)
    monkeypatch.setattr(agente.flow, 'brief', lambda *_: {})
    body = agente.JobRequest(categoria='node_atlas', diseno='demo', tema='Tema válido', voz='Sulafat')
    await agente.crear(body)
    assert create.await_args.kwargs['voice'] == 'Sulafat'


@pytest.mark.asyncio
async def test_strict_review_checks_each_declared_orientation(monkeypatch, tmp_path):
    import io
    import json
    from PIL import Image
    from src.core.agente import review
    (tmp_path / 'manifest.json').write_text(json.dumps({'duration_seconds': 20}))
    rec = {'design': 'atlas-demo'}
    producer = SimpleNamespace(get=lambda _: rec)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(flow, 'adapter', lambda _: SimpleNamespace(STRICT_REVIEW=True, REVIEW_FORMATS=('16x9', '9x16')))
    monkeypatch.setattr(flow, 'publishes_by_stage', lambda _: True)
    monkeypatch.setattr(review.catalog, 'thumbnail_enabled', lambda _: False)
    image = Image.new('RGB', (32, 18), 'black')
    image.paste('white', (0, 0, 16, 18))
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    visited = []
    async def inspect(_root, times, prepare=None, *, strict=False, orientation='16x9'):
        assert strict
        visited.append(orientation)
        return {t: buffer.getvalue() for t in times}, []
    monkeypatch.setattr(review, 'inspect_video', inspect)
    next_stage = AsyncMock()
    monkeypatch.setattr(review, '_wait_for_publication', next_stage)
    await review._review_production(producer, 'job')
    assert visited == ['16x9', '9x16']
    next_stage.assert_awaited_once()


@pytest.mark.asyncio
async def test_noticiero_strict_review_checks_both_formats(monkeypatch, tmp_path):
    import io
    import json
    from PIL import Image
    from src.core.agente import review
    from src.core.agente.designs import noticiero

    (tmp_path / 'manifest.json').write_text(json.dumps({'duration_seconds': 20}))
    rec = {'design': noticiero.DESIGN}
    producer = SimpleNamespace(get=lambda _: rec)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(flow, 'adapter', lambda _: noticiero)
    monkeypatch.setattr(review.catalog, 'thumbnail_enabled', lambda _: False)

    image = Image.new('RGB', (32, 32), 'black')
    image.paste('white', (0, 0, 16, 16))
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    visited = []

    async def inspect(_root, times, prepare=None, *, strict=False, orientation='16x9'):
        assert strict is True
        visited.append(orientation)
        return {t: buffer.getvalue() for t in times}, []

    monkeypatch.setattr(review, 'inspect_video', inspect)
    next_stage = AsyncMock()
    monkeypatch.setattr(review, '_wait_for_publication', next_stage)

    await review._review_production(producer, 'job')

    assert noticiero.STRICT_REVIEW is True
    assert noticiero.REVIEW_FORMATS == ('16x9', '9x16')
    assert visited == ['16x9', '9x16']
    next_stage.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize('module_name', ['mapas_satelitales', 'atlas_en_movimiento'])
async def test_failed_scaffold_does_not_leave_a_job_waiting(monkeypatch, tmp_path, module_name):
    import importlib
    module = importlib.import_module(f'src.core.agente.designs.{module_name}')
    rec = {'production_id': 'created-job'}
    producer = SimpleNamespace(submit=AsyncMock(return_value=rec), _update=AsyncMock(), _prepare_video=lambda *_: None)
    monkeypatch.setattr(flow, 'open_record', AsyncMock(return_value=rec))
    if module_name == "atlas_en_movimiento":
        module = importlib.import_module(f"{module.__name__}.runtime")
    monkeypatch.setattr(module, 'root_of', lambda *_: tmp_path)
    def fail(*_): raise RuntimeError('test failure')
    monkeypatch.setattr(module, '_native', lambda: SimpleNamespace(scaffold=fail))
    with pytest.raises(RuntimeError):
        await module.create(producer, category='node_atlas', design='demo', topic='Tema',
                            description='', minutes=2, short=True, character=None)
    assert producer._update.await_args.kwargs['state'] == 'failed'


def test_internal_filter_allows_terrain_without_allowing_model_names():
    from src.core.agente.designs import docs
    assert not docs.INTERNAL.search('terrain')
    assert docs.INTERNAL.search('Usa Terra para esta tarea')
