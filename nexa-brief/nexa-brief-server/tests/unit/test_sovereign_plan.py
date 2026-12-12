"""Sovereign · plan por recetas, mínimos de calidad y revisión por hojas del asistente."""
from pathlib import Path

import pytest

from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.designs import sovereign_external, sovereign_plan, sovereign_review

TEMPLATES = settings.templates_dir


def _media_for(recipes):
    media = {}
    for recipe in recipes:
        for slot in recipe['images']:
            media[f"{recipe['id'].replace('.', '-')}-{slot['slot']}".lower()[:39]] = slot['kind'] != 'fondo'
    return media


def _plan(source='oriente', factor=1.0):
    recipes = [r for r in sovereign_plan.catalog(TEMPLATES)['recipes'] if r['source'] == source]
    media = _media_for(recipes)
    shots, t = [], 0.0
    kinds = ['glitch', 'whip', 'zoomflash', 'cut', 'crossfade', 'ink']
    for n, recipe in enumerate(recipes, 1):
        end = round(t + recipe['duration'] * factor, 2)
        shot = {'id': f'p{n:02d}', 'receta': recipe['id'], 'inicio': round(t, 2), 'fin': end,
                'imagenes': {s['slot']: f"{recipe['id'].replace('.', '-')}-{s['slot']}".lower()[:39] for s in recipe['images']},
                'transicion': 'crossfade' if n == 1 else kinds[n % len(kinds)]}
        if recipe['texts']:
            shot['textos'] = {x['slot']: 'LEMA' for x in recipe['texts']}
        if recipe['shot_refs']:
            shot['planos'] = {r['slot']: f'p{(n % len(recipes)) + 1:02d}' for r in recipe['shot_refs']}
        shots.append(shot)
        t = end
    return {'plan_schema': sovereign_plan.SCHEMA_ID, 'duracion': round(t, 2), 'acabado': 'cortometraje',
            'paleta': 'soviet', 'bandera': {'field': '@red', 'ratio': 1.5}, 'planos': shots}, media


def test_catalog_covers_the_three_finished_videos_with_sheets():
    catalog = sovereign_plan.catalog(TEMPLATES)
    assert {r['source'] for r in catalog['recipes']} == {'reel', 'usa', 'oriente'}
    assert len(catalog['recipes']) >= 60
    root = sovereign_plan.recipes_root(TEMPLATES)
    for page in range(1, catalog['pages'] + 1):
        assert (root / 'sheets' / f'page-{page}.jpg').is_file()


def test_finished_video_as_plan_passes_the_quality_floor():
    plan, media = _plan('oriente', 1.0)
    scene, summary = sovereign_plan.build(TEMPLATES, plan, media)
    assert len(scene['shots']) == len(plan['planos'])
    assert sovereign_plan.quality_issues(scene, media, summary['recetas'], summary['planos_con_texto']) == []


def test_speed_adapts_recipe_to_shot_length():
    plan, media = _plan('oriente', 1.2)
    scene, _ = sovereign_plan.build(TEMPLATES, plan, media)
    assert all(0.4 <= shot.get('speed', 1) <= 2.5 for shot in scene['shots'])
    assert any(shot.get('speed') for shot in scene['shots'])


def test_three_images_and_few_shots_are_rejected():
    # Lo que entregó la prueba de Japón: pocos planos y tres imágenes para un minuto de video.
    plan, media = _plan('oriente', 1.0)
    scene, _ = sovereign_plan.build(TEMPLATES, plan, media)
    poor = {**scene, 'shots': scene['shots'][:8], 'assets': dict(list(scene['assets'].items())[:3])}
    issues = sovereign_plan.quality_issues(poor, media, None, None)
    fields = {issue['campo'] for issue in issues}
    assert {'planos', 'imagenes'} <= fields


def test_slot_class_is_checked():
    plan, media = _plan('oriente', 1.0)
    shot = next(s for s in plan['planos'] if any(media[m] for m in s['imagenes'].values()))
    cutout_slot = next(k for k, v in shot['imagenes'].items() if media[v])
    background = next(k for k, v in media.items() if not v)
    shot['imagenes'][cutout_slot] = background
    with pytest.raises(sovereign_plan.PlanError) as caught:
        sovereign_plan.build(TEMPLATES, plan, media)
    assert 'transparency' in caught.value.issue


def test_unknown_recipe_and_gaps_return_field_errors():
    plan, media = _plan('oriente', 1.0)
    plan['planos'][2]['receta'] = 'nada.s99'
    with pytest.raises(sovereign_plan.PlanError) as caught:
        sovereign_plan.build(TEMPLATES, plan, media)
    assert caught.value.field == 'planos[2].receta'
    plan, media = _plan('oriente', 1.0)
    plan['planos'][3]['inicio'] += 0.5
    with pytest.raises(sovereign_plan.PlanError) as caught:
        sovereign_plan.build(TEMPLATES, plan, media)
    assert caught.value.field == 'planos[3].inicio'


def test_scenes_require_every_recipe_sheet_and_a_plan():
    pages = sovereign_external.recipe_pages()
    with pytest.raises(flow.StageError) as caught:
        sovereign_external.require_recipes({'agente_recetas_vistas': [1]})
    assert caught.value.fields[0]['campo'] == 'recetas'
    sovereign_external.require_recipes({'agente_recetas_vistas': list(range(1, pages + 1))})


@pytest.mark.asyncio
async def test_raw_scene_is_rejected_for_the_assistant():
    with pytest.raises(flow.StageError) as caught:
        await sovereign_external.deliver_scene(None, {}, {'engine': 'sovereign', 'shots': []})
    assert caught.value.fields[0]['campo'] == 'plan_schema'


def test_scene_context_is_the_recipe_plan_contract():
    context = sovereign_external.scene_context(None, {})
    assert context['esquema'] == sovereign_plan.SCHEMA_ID
    assert len(context['recetas']) == len(sovereign_plan.catalog(TEMPLATES)['recipes'])
    assert context['ejemplo_plan']['plan_schema'] == sovereign_plan.SCHEMA_ID
    assert 'component_contract' not in context


class _Producer:
    def __init__(self, rec):
        self.rec = rec

    async def _update(self, _pid, **patch):
        self.rec.update(patch)

    def get(self, _pid):
        return self.rec


def _review_files(root: Path, shots=3):
    out = sovereign_review.review_dir(root)
    out.mkdir(parents=True)
    index = {'formats': {'16x9': 1, '9x16': 1}, 'empty': [],
             'shots': [{'id': f'p{i:02d}', 't0': i, 't1': i + 1, 'instante': i + .5, 'titulo': 'x'} for i in range(1, shots + 1)]}
    (out / 'index.json').write_text(__import__('json').dumps(index))
    for fmt in ('16x9', '9x16'):
        (out / f'hoja-{fmt}-1.jpg').write_bytes(b'jpeg')
    (root / 'manifest.json').write_text('{"duration_seconds": 60}')


@pytest.mark.asyncio
async def test_review_needs_every_sheet_then_returns_to_scenes(tmp_path, monkeypatch):
    _review_files(tmp_path)
    (tmp_path / 'work').mkdir(exist_ok=True)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    rec = {'production_id': 'x', 'agente_stage': 'revision', 'agente_wait': 'input'}
    producer = _Producer(rec)
    body = {'aprobado': False, 'notas': 'El titular del plano p02 se corta en vertical y el p03 queda vacío.',
            'problemas': [{'plano': 'p02', 'problema': 'titular cortado en 9:16'}]}
    with pytest.raises(flow.StageError):
        await sovereign_external.deliver_review(producer, rec, body)
    await sovereign_external.review_sheet(producer, rec, '16x9', 1)
    await sovereign_external.review_sheet(producer, rec, '9x16', 1)
    result = await sovereign_external.deliver_review(producer, rec, body)
    assert result['etapa'] == 'escenas' and rec['agente_stage'] == 'escenas'
    assert (tmp_path / 'work/revision-asistente.json').is_file()


@pytest.mark.asyncio
async def test_approval_with_open_problems_is_rejected(tmp_path, monkeypatch):
    _review_files(tmp_path)
    (tmp_path / 'work').mkdir(exist_ok=True)
    monkeypatch.setattr(flow, 'root_of', lambda *_: tmp_path)
    rec = {'production_id': 'x', 'agente_stage': 'revision', 'agente_wait': 'input',
           'agente_revision_vistas': ['16x9:1', '9x16:1']}
    body = {'aprobado': True, 'notas': 'Miré las dos hojas completas; todo correcto salvo un detalle.',
            'problemas': [{'plano': 'p01', 'problema': 'detalle'}]}
    with pytest.raises(flow.StageError) as caught:
        await sovereign_external.deliver_review(_Producer(rec), rec, body)
    assert caught.value.fields[0]['campo'] == 'problemas'


@pytest.mark.asyncio
async def test_recipe_sheet_endpoint_returns_image_and_records_the_view(monkeypatch):
    import base64
    from httpx import ASGITransport, AsyncClient
    from src.presentation.main import app
    from src.presentation.api.routers import agente

    record = {'production_id': 'qa-recetas', 'origin': 'agente', 'design': 'sovereign-reel',
              'agente_stage': 'guion', 'agente_wait': 'input'}
    producer = _Producer(record)
    monkeypatch.setattr(agente, 'get_producer', lambda: producer)
    app.dependency_overrides[agente.require_agent] = lambda: None
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
            response = await client.get('/api/v1/agente/jobs/qa-recetas/recetas/1')
            assert response.status_code == 200, response.text
            data = response.json()
            assert base64.b64decode(data['imagen_jpeg_base64']).startswith(b'\xff\xd8')
            assert data['recetas'] and all(r['hoja']['page'] == 1 for r in data['recetas'])
            assert record['agente_recetas_vistas'] == [1]
            assert (await client.get('/api/v1/agente/jobs/qa-recetas/recetas/99')).status_code == 422
            response = await client.post('/api/v1/agente/jobs/qa-recetas/guion', json={'segmentos': [
                {'id': 'apertura', 'text': 'Medallas y bandera sobre el puerto.'}] * 6})
            assert response.status_code == 422
            assert response.json()['detail']['campos'][0]['campo'] == 'recetas'
    finally:
        app.dependency_overrides.pop(agente.require_agent, None)


def test_sovereign_ignores_recorded_amarillista_narrative(tmp_path):
    """Un tráiler de poderío no hereda el acto pregunta, la cifra ni la miniatura C de la narrativa amarillista."""
    import json
    from src.core.explainer import narrative
    (tmp_path / "assets").mkdir()
    for design, expected in (("sovereign-reel", None), ("rough", "narrative_amarillista_v2")):
        (tmp_path / "assets" / "config.json").write_text(json.dumps(
            {"design": design, "narrative_id": "narrative_amarillista_v2"}), encoding="utf-8")
        assert narrative.recorded(tmp_path).narrative_id == expected


def test_description_size_is_checked_in_bytes(monkeypatch):
    """Una descripción japonesa corta en caracteres pero de más de 5000 bytes se rechaza al entregar, no al final."""
    from types import SimpleNamespace
    from src.core.agente import publication
    from src.core.explainer import catalog
    monkeypatch.setattr(catalog, "get_video", lambda _id: SimpleNamespace(youtube_description="日" * 2000))
    errors = publication.description_size_errors({"video_id": "x"})
    assert errors and errors[0]["campo"] == "descripcion" and "bytes" in errors[0]["problema"]
    monkeypatch.setattr(catalog, "get_video", lambda _id: SimpleNamespace(youtube_description="Texto corto"))
    assert publication.description_size_errors({"video_id": "x"}) == []
