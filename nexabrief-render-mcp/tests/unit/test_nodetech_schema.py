import asyncio
from mcp.server.fastmcp import FastMCP
from nexabrief_render_mcp.tools import produccion


def test_schema_accepts_long_scripts_and_clips():
    mcp = FastMCP('test')
    produccion.register(mcp, None)
    tools = {t.name: t for t in mcp._tool_manager.list_tools()}
    script = tools['entregar_guion'].parameters['properties']['segmentos']
    media = tools['entregar_medios'].parameters['properties']
    assert script['maxItems'] >= 135
    assert {'imagenes', 'clips'} <= media.keys()


def test_new_clip_schema_requires_license_and_attribution():
    from nexabrief_render_mcp.schemas.etapas import Clip
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Clip.model_validate({'id':'clip-1', 'url':'https://videos.pexels.com/x', 'muestra':'escena de trabajo'})
    clip = Clip.model_validate({'id':'clip-1', 'url':'https://videos.pexels.com/x',
                                'muestra':'escena de trabajo','credito':'autor','licencia':'libre'})
    assert clip.id == 'clip-1'
