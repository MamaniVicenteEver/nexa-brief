from unittest.mock import AsyncMock

import pytest
from src.core.agente import publication
from src.core.agente.designs import atlas_publication


def test_atlas_thumbnails_use_existing_shared_renderer_contract(monkeypatch):
    monkeypatch.setattr(publication, '_thumbnail_family', lambda _: 'atlas')
    for design in ('atlas-en-movimiento', 'mapas-satelitales'):
        rows = publication.thumbnail_components(design)
        assert [row['opcion'] for row in rows] == ['A', 'B', 'C']
        assert {row['componente'] for row in rows} == {'common.tabloid'}


@pytest.mark.asyncio
async def test_publication_preserves_category_and_exposes_segment_aliases(monkeypatch, tmp_path):
    rec = {'category_path': 'node_atlas/nested', 'design': 'atlas-en-movimiento'}
    monkeypatch.setattr(atlas_publication.flow, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(atlas_publication.flow, 'transcript_hint', lambda *_args, **_kw: [
        {'segmento': 'opening', 'inicio_s': 0.0, 'texto': 'First'},
        {'segmento': 'context', 'inicio_s': 8.0, 'texto': 'Second'},
    ])
    monkeypatch.setattr(publication, 'publication_context', lambda _root, **kw: {'segmentos': kw['segments']})
    mocked = AsyncMock(return_value={'ok': True})
    monkeypatch.setattr(publication, 'deliver', mocked)
    context = atlas_publication.brief(rec, tmp_path)['limites']
    assert [r['segmento'] for r in context['segmentos']] == ['s01', 's02']
    await atlas_publication.deliver(object(), rec, {})
    assert mocked.await_args.kwargs['category'] == 'node_atlas'
    assert mocked.await_args.kwargs['segment_starts'] == {'opening': 0.0, 'context': 8.0, 's01': 0.0, 's02': 8.0}


def test_atlas_publication_context_does_not_offer_clips_as_thumbnail_images(monkeypatch, tmp_path):
    import json
    (tmp_path / 'licencias.json').write_text(json.dumps({'medios': [
        {'id': 'photo', 'archivo': 'photo.jpg', 'muestra': 'photo'},
        {'id': 'clip', 'archivo': 'clip.mp4', 'muestra': 'clip'},
    ]}))
    monkeypatch.setattr(publication, '_thumbnail_family', lambda _: 'atlas')
    monkeypatch.setattr(publication, 'thumbnail_components', lambda _: [])
    monkeypatch.setattr(publication, 'publication_rules', lambda _: {})
    result = publication.publication_context(tmp_path, design_id='demo', category='node_atlas',
                                             example_payload={}, segments=[], strategies=object())
    assert [item['id'] for item in result['medios']] == ['photo']
