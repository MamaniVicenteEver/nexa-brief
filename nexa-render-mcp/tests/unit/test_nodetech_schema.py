import asyncio
from mcp.server.fastmcp import FastMCP
from nexa_render_mcp.tools import production


def test_schema_accepts_long_scripts_and_clips():
    mcp = FastMCP('test')
    production.register(mcp, None)
    tools = {t.name: t for t in mcp._tool_manager.list_tools()}
    script = tools['entregar_guion'].parameters['properties']['segmentos']
    media = tools['entregar_medios'].parameters['properties']
    assert script['maxItems'] >= 135
    assert {'imagenes', 'clips'} <= media.keys()


def test_legacy_tool_names_and_parameters_remain_available():
    mcp = FastMCP('test')
    production.register(mcp, None)
    tools = {t.name: t for t in mcp._tool_manager.list_tools()}

    assert {'crear_video', 'entregar_guion', 'consultar_trabajo'} <= tools.keys()
    create = tools['crear_video'].parameters['properties']
    assert {'categoria_id', 'diseno_id', 'tema', 'detalles', 'duracion_min', 'personaje_id', 'estilo'} <= create.keys()
    assert any(choice.get('pattern') == '^[a-z][a-z0-9-]{0,63}$'
               for choice in create['estilo']['anyOf'])


def test_new_clip_schema_requires_license_and_attribution():
    from nexa_render_mcp.schemas.stages import Clip
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Clip.model_validate({'id':'clip-1', 'url':'https://videos.pexels.com/x', 'muestra':'escena de trabajo'})
    clip = Clip.model_validate({'id':'clip-1', 'url':'https://videos.pexels.com/x',
                                'muestra':'escena de trabajo','credito':'autor','licencia':'libre'})
    assert clip.id == 'clip-1'
    assert clip.subject == 'escena de trabajo'
    assert clip.model_dump(by_alias=True)['muestra'] == 'escena de trabajo'


def test_schema_fields_keep_legacy_wire_names_while_python_fields_are_english():
    from nexa_render_mcp.schemas.stages import FinalPublication, Source

    source = Source.model_validate({'titulo': 'A valid source', 'url': 'https://example.com/source', 'fecha': '2026-11-27'})
    assert source.title == 'A valid source'
    assert source.model_dump(by_alias=True) == {
        'titulo': 'A valid source', 'url': 'https://example.com/source', 'fecha': '2026-11-27'
    }

    publication_fields = FinalPublication.model_json_schema()['properties']
    assert {'titulos', 'miniatura', 'descripcion', 'etiquetas', 'comentario_fijado'} <= publication_fields.keys()


def test_segments_allow_design_specific_research_fields_without_changing_legacy_dump():
    from nexa_render_mcp.schemas.stages import Segment
    legacy = Segment.model_validate({'id': 's01', 'text': 'Una explicación suficientemente larga.'})
    assert legacy.model_dump(exclude_none=True, by_alias=True) == {
        'id': 's01', 'text': 'Una explicación suficientemente larga.'}
    extended = Segment.model_validate({'id': 's01', 'text': 'Una explicación suficientemente larga.',
        'fact_ids': ['fact-01'], 'claim_ids': ['F01'], 'loop': 'abre', 'delivery_note': 'tono sereno', 'chapter': 'Contexto', 'visual_intent': 'Mapa'})
    assert extended.fact_ids == ['fact-01']
    assert extended.claim_ids == ['F01'] and extended.loop == 'abre'
