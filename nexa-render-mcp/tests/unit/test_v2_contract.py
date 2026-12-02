"""Round-trip checks for the additive English v2 MCP contract."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from nexa_render_mcp.security.error_mask import ApiError, masked_v2, to_tool_error, to_v2_tool_error
from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import catalog, production, v2


async def call(mcp, name, arguments):
    result = await mcp.call_tool(name, arguments)
    return result if isinstance(result, dict) else json.loads(result[0].text)


def make_publication():
    return {
        "titles": {
            "youtube": [{"option": "A", "text": "A useful headline", "strategy": 1, "emotion": "curiosity"}],
            "selected": "A",
            "facebook": {"title": "A Facebook title", "first_line": "A useful first line"},
            "tiktok": {"text": "A concise caption"},
        },
        "thumbnail": {
            "selected": "A",
            "text": {"lines": ["First headline", "Second headline"], "highlight": "First", "pair": "B"},
            "text_image": {
                "text": "A short thumbnail", "image": "foto-1", "side": "right",
                "composition": "Place the image to the right", "pair": "A",
                "review": [{"image": "foto-1", "verdict": "selected", "reason": "Clear subject"}],
            },
        },
        "description": {
            "hook": "A compelling opening sentence.",
            "context": "A detailed contextual explanation for the selected topic.",
            "reflection": "A useful reflection for the audience.",
            "question": "What do you think about this?",
            "chapters": [{"segment": "s01", "title": "Opening"}],
            "thanks": "Thanks for watching",
            "thanks_topic": "The topic",
        },
        "tags": {
            "youtube": ["topic"], "youtube_hashtags": ["#topic"],
            "tiktok": ["topic"], "facebook": ["topic"],
        },
        "pinned_comment": "Share your thoughts about this topic.",
    }


def test_publication_context_uses_v2_envelope_and_preserves_native_parameters():
    publication = v2.FinalPublication.model_validate(make_publication())
    backend_example = v2._to_backend_final_publication(publication)
    context = {
        "categoria": "node_atlas",
        "reglas": {"titulos": {"cantidad": 3, "ganchos": [{"numero": 1, "nombre": "Hook", "plantilla": "Text"}]},
                   "miniaturas": {"solo_texto": {"palabras": [5, 9]}},
                   "etiquetas": {"hashtags_obligatorios": {"plataforma_nativa": ["#tema"]}},
                   "custom_extension": {"cantidad": "leave unchanged"}},
        "miniaturas": [{"opcion": "A", "parametros": {"texto_nativo": {"type": "string"}}}],
        "medios": [{"id": "foto-1", "muestra": "A photo", "licencia": "CC0", "credito": "Author"}],
        "segmentos": [{"segmento": "s01", "inicio_s": 0, "texto": "Spoken text"}],
        "ejemplo": backend_example,
    }

    translated = v2._publication_context_from_backend(context)

    assert translated["category"] == "node_atlas"
    assert translated["rules"]["titles"]["hooks"][0] == {"number": 1, "name": "Hook", "template": "Text"}
    assert translated["rules"]["thumbnails"]["text_only"]["words"] == [5, 9]
    assert translated["rules"]["tags"]["required_hashtags"] == {"plataforma_nativa": ["#tema"]}
    assert translated["rules"]["custom_extension"] == {"cantidad": "leave unchanged"}
    assert translated["thumbnail_components"][0]["parameters"] == {"texto_nativo": {"type": "string"}}
    assert translated["media"][0]["license"] == "CC0"
    assert translated["segments"][0]["segment_id"] == "s01"
    assert translated["example"]["thumbnail"]["text_image"]["review"][0]["verdict"] == "selected"
    assert v2._to_backend_final_publication(v2.FinalPublication.model_validate(translated["example"])) == backend_example


def test_publication_context_rejects_conflicting_names():
    with pytest.raises(ApiError) as error:
        v2._publication_context_from_backend({"categoria": "node_atlas", "category": "other"})
    assert error.value.code == "ERR_UNAVAILABLE"


def test_partial_publication_example_translates_structure_without_validating_placeholders():
    partial = {"titulos": {"youtube": [{"opcion": "<opcion>", "texto": "<titulo>"}]},
               "miniatura": {"texto_imagen": {"revision": [{"veredicto": "elegida", "razon": "<motivo>"}]}}}
    example = v2._publication_context_from_backend({"ejemplo": partial})["example"]
    assert example["titles"]["youtube"][0] == {"option": "<opcion>", "text": "<titulo>"}
    assert example["thumbnail"]["text_image"]["review"][0] == {"verdict": "selected", "reason": "<motivo>"}


@pytest.mark.asyncio
async def test_v2_publication_instructions_expose_english_context(tmp_path):
    store = Store(tmp_path / "mcp.db")
    job_id = store.new_job("owner", "internal-id")
    example = v2._to_backend_final_publication(v2.FinalPublication.model_validate(make_publication()))
    backend = SimpleNamespace(json=AsyncMock(return_value={
        "_design_key": "atlas-en-movimiento", "etapa": "publicacion",
        "limites": {"categoria": "node_atlas", "ejemplo": example,
                    "medios": [{"id": "foto-1", "muestra": "A photo"}]},
    }))
    mcp = FastMCP("test")
    v2.register(mcp, SimpleNamespace(user=lambda _scope: "owner", store=store, backend=backend))

    result = await call(mcp, "v2_get_stage_instructions", {"job_id": job_id})

    assert result["stage"] == "publication"
    assert result["limits"]["example"]["titles"]["selected"] == "A"
    assert result["limits"]["media"][0]["subject"] == "A photo"
    assert "_design_key" not in result


@pytest.mark.asyncio
async def test_v2_catalog_stage_payloads_and_scene_contract_round_trip(tmp_path):
    backend_catalog = {
        "categorias": [{"id": "node_atlas", "nombre": "NodeAtlas", "disenos": [{
            "id": "atlas-en-movimiento", "nombre": "Atlas", "descripcion": "Mapas", "formato": "16:9",
            "requiere_personaje": False, "personajes": [], "estilos": [{"id": "v4-atlas", "nombre": "V4 Atlas", "descripcion": "Mapa"}],
            "estilo_predeterminado": "v4-atlas", "voces": [{"id": "Orus", "nombre": "Orus"}], "voz_predeterminada": "Orus",
        }]}],
        "duraciones": {"short": 2},
    }
    sent = {}

    async def backend(method, path, body=None, *, idempotency_key=None):
        if path == "/capabilities":
            return {"idempotent_creation": 1}
        if path == "/catalogo":
            return backend_catalog
        sent[path] = body
        if path == "/jobs":
            return {"job_id": "internal-123", "estado": "needs_input", "siguiente": "ver_instrucciones"}
        if path == "/jobs/internal-123":
            return {"estado": "processing", "mensaje": "The voice is rendering."}
        if path.endswith("/avance"):
            return {"estado": "processing", "escenas": [{"id": "s01", "inicio_s": 0}]}
        if path.endswith("/resultado"):
            return {
                "estado": "completed", "video_id": "private-video-id", "titulo": "Finished title",
                "ubicacion": "Biblioteca", "listo_para_grabar": True, "grabado": False,
            }
        if path.endswith("/investigacion"):
            return {
                "estado": "needs_input", "siguiente": "entregar_guion",
                "instrucciones": {"etapa": "guion", "escenas": {"campo_especifico": "keep"}},
                "fuentes": body["fuentes"], "extra_backend": {"clave": "preserve"},
            }
        if path.endswith("/guion"):
            return {"estado": "needs_input", "segmentos": body["segmentos"]}
        if path.endswith("/medios"):
            return {"estado": "needs_input", "imagenes": body["imagenes"]}
        if path.endswith("/instrucciones"):
            return {"_design_key": "atlas-en-movimiento", "etapa": "escenas",
                    "limites": {"formato_del_plan": {"lugares": {}, "segmentos": []}},
                    "segmentos": [{"segmento": "s01", "inicio_s": 0}],
                    "estilo": {"id": "v4-atlas", "nombre": "Atlas"}}
        if path.endswith("/escenas"):
            return {"estado": "processing", "escenas": {"respuesta_especifica": True}}
        if path.endswith("/publicacion"):
            return {"estado": "processing", "publicacion": body}
        raise AssertionError(path)

    api = SimpleNamespace(json=AsyncMock(side_effect=backend))
    ctx = SimpleNamespace(
        user=lambda _: "owner",
        store=Store(tmp_path / "mcp.db"),
        backend=api,
        settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0),
    )
    mcp = FastMCP("test")
    catalog.register(mcp, ctx)
    production.register(mcp, ctx)
    v2.register(mcp, ctx)

    categories = await call(mcp, "v2_list_categories", {})
    assert categories == {"categories": [{"category_id": categories["categories"][0]["category_id"], "name": "NodeAtlas"}], "next_tool": "v2_list_designs"}
    category_id = categories["categories"][0]["category_id"]
    designs = await call(mcp, "v2_list_designs", {"category_id": category_id})
    design = designs["designs"][0]
    assert design["styles"][0]["id"] == "v4-atlas"
    assert design["default_style_id"] == "v4-atlas"
    assert design["voices"][0]["id"] == "Orus"
    assert designs["next_tool"] == "v2_create_video"

    created = await call(mcp, "v2_create_video", {
        "category_id": category_id, "design_id": design["design_id"], "topic": "A topic about maps",
        "style_id": "v4-atlas", "voice_id": "Orus",
    })
    assert created["job_id"].startswith("job_")
    assert created["state"] == "needs_input"
    assert created["next_tool"] == "v2_get_stage_instructions"
    assert sent["/jobs"] == {
        "categoria": "node_atlas", "diseno": "atlas-en-movimiento", "tema": "A topic about maps",
        "detalles": "", "estilo": "v4-atlas", "voz": "Orus",
    }
    job_id = created["job_id"]

    status = await call(mcp, "v2_get_job_status", {"job_id": job_id})
    assert status["message"] == "The voice is rendering."
    assert "mensaje" not in status.get("backend_extensions", {})

    progress = await call(mcp, "v2_get_progress", {"job_id": job_id})
    assert progress["progress"] == [{"id": "s01", "inicio_s": 0}]
    assert "scene_contract" not in progress

    result = await call(mcp, "v2_get_result", {"job_id": job_id})
    assert result["title"] == "Finished title"
    assert result["location"] == "Library"
    assert result["ready_to_record"] is True
    assert result["recorded"] is False
    assert "private-video-id" not in json.dumps(result)
    assert "backend_extensions" not in result

    research = await call(mcp, "v2_submit_research", {
        "job_id": job_id, "markdown": "r" * 600,
        "sources": [{"title": f"Source {i}", "url": f"https://example.com/{i}", "date": "2026-11-28"} for i in range(3)],
    })
    assert research["next_tool"] == "v2_submit_script"
    assert research["design_instructions"] == {"etapa": "guion", "escenas": {"campo_especifico": "keep"}}
    assert research["sources"][0] == {"title": "Source 0", "url": "https://example.com/0", "date": "2026-11-28"}
    assert research["backend_extensions"] == {"extra_backend": {"clave": "preserve"}}
    assert sent[f"/jobs/internal-123/investigacion"]["fuentes"][0] == {
        "titulo": "Source 0", "url": "https://example.com/0", "fecha": "2026-11-28",
    }

    script_response = await call(mcp, "v2_submit_script", {
        "job_id": job_id,
        "segments": [{"id": f"s{i:02}", "text": "Text long enough to satisfy the segment contract.", "loop": "open" if i == 1 else "none"} for i in range(1, 4)],
    })
    assert sent[f"/jobs/internal-123/guion"]["segmentos"][0]["loop"] == "abre"
    assert "segments" not in sent[f"/jobs/internal-123/guion"]
    assert script_response["segments"][0]["loop"] == "open"

    media_response = await call(mcp, "v2_submit_media", {
        "job_id": job_id, "images": [{"id": "foto-1", "url": "https://example.com/foto.jpg", "subject": "A regional map", "license": "free license", "credit": "Example author"}],
    })
    assert sent[f"/jobs/internal-123/medios"]["imagenes"][0] == {
        "id": "foto-1", "url": "https://example.com/foto.jpg", "muestra": "A regional map",
        "licencia": "free license", "credito": "Example author",
    }
    assert media_response["images"][0]["subject"] == "A regional map"

    instructions = await call(mcp, "v2_get_stage_instructions", {"job_id": job_id})
    assert instructions["limits"]["scene_plan_example"] == {"places": {}, "segments": []}
    assert instructions["segments"] == [{"segment_id": "s01", "start_seconds": 0}]
    assert instructions["style_context"] == {"id": "v4-atlas", "name": "Atlas"}
    assert "_design_key" not in instructions

    scenes = {"segments": [{"id": "s01", "plan": {
        "text": {"headline": "A supported headline"},
        "components": [{"type": "army.advance", "anchor": "word", "parameters": {"native_field": "keep"}}],
    }}]}
    scene_response = await call(mcp, "v2_submit_scenes", {"job_id": job_id, "scenes": scenes})
    assert sent[f"/jobs/internal-123/escenas"] == {"segmentos": [{"id": "s01", "plan": {
        "texto": {"titular": "A supported headline"},
        "componentes": [{"tipo": "army.advance", "ancla": "word", "parametros": {"native_field": "keep"}}],
    }}]}
    assert scene_response["scene_contract"] == {"respuesta_especifica": True}

    publication_response = await call(mcp, "v2_submit_publication", {"job_id": job_id, "publication": make_publication()})
    sent_publication = sent[f"/jobs/internal-123/publicacion"]
    assert sent_publication["titulos"]["elegido"] == "A"
    assert sent_publication["miniatura"]["texto_imagen"]["revision"][0]["veredicto"] == "elegida"
    assert "titles" not in sent_publication
    assert publication_response["publication"]["thumbnail"]["text_image"]["review"][0]["verdict"] == "selected"


def test_v2_tools_add_english_names_without_changing_legacy_tools():
    mcp = FastMCP("test")
    catalog.register(mcp, None)
    production.register(mcp, None)
    v2.register(mcp, None)
    tools = {tool.name: tool for tool in mcp._tool_manager.list_tools()}
    legacy_names = {
        "listar_categorias", "listar_disenos", "crear_video", "ver_instrucciones",
        "entregar_investigacion", "entregar_guion", "entregar_medios", "entregar_escenas",
        "entregar_publicacion", "consultar_trabajo", "reintentar_trabajo", "resultado", "ver_avance",
    }
    v2_names = {
        "v2_list_categories", "v2_list_designs", "v2_create_video", "v2_get_stage_instructions",
        "v2_submit_research", "v2_submit_script", "v2_submit_media", "v2_submit_scenes",
        "v2_submit_publication", "v2_get_job_status", "v2_retry_job", "v2_get_result", "v2_get_progress",
    }
    assert legacy_names | v2_names <= set(tools)
    assert all(tools[name].output_schema is None for name in legacy_names | v2_names)
    old_parameters = tools["crear_video"].parameters["properties"]
    assert {"categoria_id", "diseno_id", "tema"} <= set(old_parameters)
    v2_parameters = tools["v2_create_video"].parameters["properties"]
    assert {"category_id", "design_id", "topic"} <= set(v2_parameters)
    assert not {"categoria_id", "diseno_id", "tema"} & set(v2_parameters)


def test_v2_error_envelope_is_english_and_legacy_envelope_is_unchanged():
    error = json.loads(str(to_v2_tool_error("ERR_INVALID_INPUT", [{"campo": "categoria_id", "problema": "invalid format"}])))
    legacy_error = json.loads(str(to_tool_error("ERR_INVALID_INPUT", [{"campo": "categoria_id", "problema": "invalid format"}])))
    assert error["code"] == "ERR_INVALID_INPUT"
    assert error["message"] == "Some input is invalid."
    assert error["fields"] == [{"field": "category_id", "issue": "invalid format"}]
    assert {"codigo", "mensaje", "campos"} <= set(legacy_error)


@pytest.mark.asyncio
async def test_masked_v2_uses_english_error_envelope():
    @masked_v2
    async def failing_tool():
        raise ApiError("ERR_INVALID_INPUT", [{"campo": "tema", "problema": "invalid"}])

    with pytest.raises(ToolError) as caught:
        await failing_tool()
    assert json.loads(str(caught.value)) == {
        "code": "ERR_INVALID_INPUT", "message": "Some input is invalid.",
        "correlation_id": json.loads(str(caught.value))["correlation_id"],
        "fields": [{"field": "topic", "issue": "invalid"}],
    }


@pytest.mark.asyncio
async def test_masked_v2_translates_indexed_error_paths():
    @masked_v2
    async def failing_tool():
        raise ApiError("ERR_INVALID_INPUT", [
            {"campo": "fuentes[0]", "problema": "invalid URL"},
            {"campo": "segmentos[1].texto", "problema": "text is too short"},
        ])

    with pytest.raises(ToolError) as caught:
        await failing_tool()
    payload = json.loads(str(caught.value))
    assert payload["fields"] == [
        {"field": "sources[0]", "issue": "invalid URL"},
        {"field": "segments[1].text", "issue": "text is too short"},
    ]


def test_v2_translates_indexed_paths_in_job_response_errors():
    from nexa_render_mcp.tools.v2 import _field_errors_to_english

    assert _field_errors_to_english([
        {"campo": "fuentes[0]", "problema": "invalid URL"},
        {"campo": "segmentos[1].texto", "problema": "text is too short"},
    ]) == [
        {"field": "sources[0]", "issue": "invalid URL"},
        {"field": "segments[1].text", "issue": "text is too short"},
    ]


def test_v2_translates_all_background_stage_names():
    from nexa_render_mcp.tools.v2 import _translate_job_response
    for source, expected in [('voz', 'voice'), ('transcripcion', 'transcription'),
                             ('revision', 'review'), ('miniaturas', 'thumbnails'), ('listo', 'ready')]:
        assert _translate_job_response({'etapa': source}, 'job_0000000000')['stage'] == expected


def test_v2_never_exposes_internal_design_key():
    from nexa_render_mcp.tools.v2 import _translate_job_response

    result = _translate_job_response({"_design_key": "atlas-cinematico", "etapa": "escenas"}, "job_0000000000")
    assert "_design_key" not in json.dumps(result)
    assert result["stage"] == "scenes"


@pytest.mark.asyncio
async def test_scene_submission_fails_closed_when_backend_design_is_unknown(tmp_path):
    store = Store(tmp_path / "mcp.db")
    job_id = store.new_job("owner", "internal-123")
    backend = SimpleNamespace(json=AsyncMock(return_value={"etapa": "escenas"}))
    context = SimpleNamespace(user=lambda _scope: "owner", store=store, backend=backend)
    mcp = FastMCP("test")
    v2.register(mcp, context)

    with pytest.raises(ToolError) as caught:
        await mcp.call_tool("v2_submit_scenes", {"job_id": job_id, "scenes": {"segments": []}})
    assert "ERR_UNAVAILABLE" in str(caught.value)
    assert backend.json.await_count == 1
    assert backend.json.await_args.args[:2] == ("GET", "/jobs/internal-123/instrucciones")
