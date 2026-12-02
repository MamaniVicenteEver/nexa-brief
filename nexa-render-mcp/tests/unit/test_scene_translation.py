"""Focused reversible checks for explicit design-owned scene translations."""
from copy import deepcopy

import pytest

from nexa_render_mcp.tools.scene_translation import (
    SceneTranslationError,
    supports_scene_translation,
    translate_scene_error_path,
    translate_scene_from_backend,
    translate_scene_instructions_from_backend,
    translate_scene_limits_from_backend,
    translate_scene_to_backend,
)


@pytest.mark.parametrize(("design", "native", "public"), [
    ("noticiero", "segmentos[1].piezas[0].tipo", "segments[1].pieces[0].type"),
    ("atlas-cinematico", "segmentos[0].piezas[0].parametros.titulo", "segments[0].pieces[0].parameters.titulo"),
    ("atlas-en-movimiento", "segmentos[0].plan.componentes[0].ancla", "segments[0].plan.components[0].anchor"),
    ("mapas-satelitales", "segmentos[0].camara[0].campos.titulo", "segments[0].camera[0].fields.titulo"),
    ("rough", "planos[0].parametros.titulo", "shots[0].parameters.titulo"),
    ("cara-a-cara", "sujetos[0].medio", "subjects[0].media_id"),
    ("cara-a-cara", "planos.0.modo", "shots.0.mode"),
    ("noticiero", "lugares.categoria", "places.categoria"),
])
def test_scene_error_paths_follow_design_schema_and_keep_native_names(design, native, public):
    assert translate_scene_error_path(design, native) == public


@pytest.mark.parametrize(
    ("design", "public", "native"),
    [
        (
            "atlas-en-movimiento",
            {
                "places": {"La Paz": [-68.1, -16.5]},
                "segments": [{
                    "id": "s01",
                    "plan": {
                        "camera": {"center": [-68.1, -16.5], "zoom": 5},
                        "text": {"date": "2026-11-28", "place": "La Paz", "headline": "Dato real", "year": "2026", "jump": "Intro"},
                        "components": [{"type": "army.advance", "anchor": "palabra", "offset_seconds": 0.2,
                                       "duration_seconds": 8, "parameters": {"at": [-68.1, -16.5], "flag": "BO", "titulo": "opaque"}}],
                        "media": [{"type": "document.clip", "anchor": "archivo", "parameters": {"media_id": "foto-1"}}],
                    },
                }],
            },
            {
                "lugares": {"La Paz": [-68.1, -16.5]},
                "segmentos": [{
                    "id": "s01",
                    "plan": {
                        "camara": {"center": [-68.1, -16.5], "zoom": 5},
                        "texto": {"fecha": "2026-11-28", "lugar": "La Paz", "titular": "Dato real", "year": "2026", "salto": "Intro"},
                        "componentes": [{"tipo": "army.advance", "ancla": "palabra", "desfase_s": 0.2,
                                         "duracion_s": 8, "parametros": {"at": [-68.1, -16.5], "flag": "BO", "titulo": "opaque"}}],
                        "medios": [{"tipo": "document.clip", "ancla": "archivo", "parametros": {"media_id": "foto-1"}}],
                    },
                }],
            },
        ),
        (
            "atlas-cinematico",
            {
                "places": {"La Paz": [-68.1, -16.5]},
                "regions": {"Andes": ["BO"]},
                "segments": [{"id": "s01", "camera": [{"component": "atlas.cameraFly", "anchor": "@frontera", "parameters": {"focus": "Andes", "center": [1, 2]}, "duration": 4}],
                             "pieces": [{"component": "atlas.metric", "parameters": {"value": 10, "dataRef": "censo", "titulo": "keep"}, "anchor": "@dato", "until": "s02"}]}],
                "look_changes": [{"look": "espacio", "anchor": "@inicio", "duration": 1.2}],
                "animations": [{"segment": "s01", "piece": 0, "enter": {"style": "fade", "duration": 1}, "exit": {"style": "rise", "duration": 2}, "until": "@fin"}],
                "data": [{"id": "censo", "fact_id": "fact-pop-2025"}],
                "opening": {"component": "atlas.introv1", "parameters": {"text": "VERDAD", "tipo": "opaque"}},
                "captions": {"component": "atlas.captions", "parameters": {"maxWords": 4}},
                "closing": {"component": "atlas.outrov1", "title": "Cierre", "duration": 8, "focus": "Andes", "look": "espacio", "subtitle": "Una frase"},
            },
            {
                "lugares": {"La Paz": [-68.1, -16.5]}, "regiones": {"Andes": ["BO"]},
                "segmentos": [{"id": "s01", "camara": [{"componente": "atlas.cameraFly", "ancla": "@frontera", "parametros": {"focus": "Andes", "center": [1, 2]}, "duracion": 4}],
                               "piezas": [{"componente": "atlas.metric", "parametros": {"value": 10, "dataRef": "censo", "titulo": "keep"}, "ancla": "@dato", "hasta": "s02"}]}],
                "cambios_look": [{"look": "espacio", "ancla": "@inicio", "duracion": 1.2}],
                "animaciones": [{"segmento": "s01", "pieza": 0, "entrada": {"estilo": "fade", "duracion": 1}, "salida": {"estilo": "rise", "duracion": 2}, "hasta": "@fin"}],
                "datos": [{"id": "censo", "fact_id": "fact-pop-2025"}],
                "apertura": {"componente": "atlas.introv1", "parametros": {"text": "VERDAD", "tipo": "opaque"}},
                "subtitulos": {"componente": "atlas.captions", "parametros": {"maxWords": 4}},
                "cierre": {"componente": "atlas.outrov1", "titulo": "Cierre", "duracion": 8, "focus": "Andes", "look": "espacio", "subtitulo": "Una frase"},
            },
        ),
        (
            "sandbox-a476d9552a6cf43f01c78eb8",
            {
                "places": {"La Paz": [-68.1, -16.5]}, "regions": {"Andes": ["BO"]},
                "closing": {"type": 1, "lines": [{"text": "Texto visible"}], "meta": "contenido arbitrario"},
                "segments": [{"id": "s01", "camera": [{"t": 0, "center": "La Paz", "focus": "BO"}],
                              "pieces": [{"type": "highlight", "t": "@capital", "region": "BO", "color": "#cc0000", "custom": "stay"}]}],
            },
            {
                "lugares": {"La Paz": [-68.1, -16.5]}, "regiones": {"Andes": ["BO"]},
                "cierre": {"tipo": 1, "lineas": [{"text": "Texto visible"}], "meta": "contenido arbitrario"},
                "segmentos": [{"id": "s01", "camara": [{"t": 0, "center": "La Paz", "focus": "BO"}],
                               "piezas": [{"tipo": "highlight", "t": "@capital", "region": "BO", "color": "#cc0000", "custom": "stay"}]}],
            },
        ),
        (
            "mapas-satelitales",
            {
                "places": {"Uyuni": [-66.8, -20.1]}, "regions": {"South": {"poly": [[-68, -19], [-66, -19], [-66, -21]], "within": "Bolivia"}},
                "satellites": [{"piece": "map.satellite", "parameters": {"id": "foto-1", "bounds": [-71, -66, -25, -17], "lugares": "opaque"}}],
                "windows": {"piece": "proto.media-window", "parameters": {"items": [{"id": "foto-1", "at": "@Uyuni", "dur": 5}]}}
                ,"intro": {"piece": "proto.intro", "parameters": {"text": "MAPA"}},
                "captions": {"piece": "proto.captions", "parameters": {"maxWords": 4}},
                "segments": [{"id": "s01", "camera": [{"anchor": "@1879", "fields": {"focus": ["Bolivia"], "center": [1, 2]}}],
                              "layers": [{"piece": "map.layer.fill", "anchor": "@1879", "exit": "@tratado", "parameters": {"region": "Bolivia", "color": "#e3122a"}}]}],
            },
            {
                "lugares": {"Uyuni": [-66.8, -20.1]}, "regiones": {"South": {"poly": [[-68, -19], [-66, -19], [-66, -21]], "within": "Bolivia"}},
                "satelites": [{"pieza": "map.satellite", "parametros": {"id": "foto-1", "bounds": [-71, -66, -25, -17], "lugares": "opaque"}}],
                "ventanas": {"pieza": "proto.media-window", "parametros": {"items": [{"id": "foto-1", "at": "@Uyuni", "dur": 5}]}},
                "intro": {"pieza": "proto.intro", "parametros": {"text": "MAPA"}},
                "captions": {"pieza": "proto.captions", "parametros": {"maxWords": 4}},
                "segmentos": [{"id": "s01", "camara": [{"ancla": "@1879", "campos": {"focus": ["Bolivia"], "center": [1, 2]}}],
                               "capas": [{"pieza": "map.layer.fill", "ancla": "@1879", "salida": "@tratado", "parametros": {"region": "Bolivia", "color": "#e3122a"}}]}],
            },
        ),
    ],
)
def test_nodeatlas_scene_contracts_round_trip_without_translating_native_values(design, public, native):
    original = deepcopy(public)
    assert supports_scene_translation(design)
    assert translate_scene_to_backend(design, public) == native
    assert translate_scene_from_backend(design, native) == public
    assert public == original


@pytest.mark.parametrize(("design", "piece"), [
    ("rough", "rough.photo"),
    ("imperio", "imperio.archive"),
    ("binary", "binary.frame"),
    ("acuarela", "acuarela.photo"),
    ("carta", "carta.nota"),
    ("collage", "collage.headline"),
    ("cronica", "cronica.slide"),
    ("enmienda", "enmienda.document"),
    ("grunge", "grunge.photo"),
    ("pelicula", "pelicula.photo"),
    ("periodico", "periodico.photo"),
    ("pop", "pop.frame"),
    ("memorias", "memorias.scene"),
])
def test_explainer_storyboard_translates_fields_and_keeps_catalog_params_opaque(design, piece):
    public = {
        "shots": [{
            "type": piece, "second": 0, "duration": 5, "layer": "main",
            "parameters": {"src": "foto-1.jpg", "text": "Keep this", "ancla": "opaque-native-param"},
            "shows": "Una imagen", "query": "tema", "media_review": "verificada", "relation": "explica el hecho",
        }],
    }
    native = {
        "planos": [{
            "tipo": piece, "segundo": 0, "duracion": 5, "capa": "main",
            "parametros": {"src": "foto-1.jpg", "text": "Keep this", "ancla": "opaque-native-param"},
            "muestra": "Una imagen", "busqueda": "tema", "revision_medio": "verificada", "relacion": "explica el hecho",
        }],
    }
    assert translate_scene_to_backend(design, public) == native
    assert translate_scene_from_backend(design, native) == public


def test_face_to_face_scene_contract_translates_spanish_structure_and_keeps_ids_enums_and_copy():
    public = {
        "subjects": [{"id": "leader-1", "title": "President", "media_id": "portrait-1", "fit": "cover"}],
        "shots": [{"time": "@opening", "mode": "duo", "focus": "right", "headline": "A direct question", "pose": "talk", "subjects": ["leader-1"]}],
        "supporting_media": [{"subject": "leader-1", "media_id": "photo-1", "at": 23.5, "duration": 4}],
    }
    native = {
        "sujetos": [{"id": "leader-1", "titulo": "President", "medio": "portrait-1", "fit": "cover"}],
        "planos": [{"t": "@opening", "modo": "duo", "focus": "right", "titular": "A direct question", "pose": "talk", "sujetos": ["leader-1"]}],
        "apoyos": [{"sujeto": "leader-1", "medio": "photo-1", "at": 23.5, "dur": 4}],
    }
    assert translate_scene_to_backend("cara-a-cara", public) == native
    assert translate_scene_from_backend("cara-a-cara", native) == public


def test_cinematic_translates_only_explicit_media_and_flag_references():
    public = {"segments": [{"id": "s01", "pieces": [
        {"component": "atlas.flag", "anchor": "@flag", "parameters": {
            "src": {"flag": "US"}, "image": {"media": "photo-1"},
            "native": {"media": "keep", "other": "unchanged"},
        }},
    ]}]}
    native = translate_scene_to_backend("atlas-cinematico", public)
    params = native["segmentos"][0]["piezas"][0]["parametros"]
    assert params["src"] == {"bandera": "US"}
    assert params["image"] == {"medio": "photo-1"}
    assert params["native"] == {"media": "keep", "other": "unchanged"}
    assert translate_scene_from_backend("atlas-cinematico", native) == public


@pytest.mark.parametrize(
    ("design", "wire_limits", "expected_plan_key", "expected_root_key"),
    [
        ("atlas-en-movimiento", {"formato_del_plan": {"lugares": {}, "segmentos": []}, "reglas": {"anclas": "texto"}}, "scene_plan_example", "rules"),
        ("atlas-cinematico", {"plan": {"lugares": {}, "segmentos": []}, "componentes": []}, "scene_plan", "components"),
        ("sandbox-a476d9552a6cf43f01c78eb8", {"formato_del_plan": {"lugares": {}, "segmentos": []}, "camara": ["focus"]}, "scene_plan_example", "camera_fields"),
        ("mapas-satelitales", {"plan": {"lugares": {}, "segmentos": []}, "ventanas": {"duracion_s": [0.5, 30]}}, "scene_plan", "windows"),
        ("rough", {"formato": {"planos": []}, "reglas": {"segundo_o_ancla": "texto"}}, "scene_plan_example", "rules"),
        ("cara-a-cara", {"ejemplo": {"sujetos": [], "planos": [], "apoyos": []}, "planos_min": 12}, "scene_plan_example", "minimum_shots"),
    ],
)
def test_scene_instruction_limits_translate_only_explicit_schema_keys(design, wire_limits, expected_plan_key, expected_root_key):
    public = translate_scene_limits_from_backend(design, wire_limits)
    assert expected_plan_key in public
    assert expected_root_key in public


def test_motion_example_uses_full_scene_shape_and_translates_nested_fields():
    limits = {"formato_del_plan": {"lugares": {"A": [1, 2]}, "segmentos": [{
        "id": "s01", "plan": {"camara": {"zoom": 5}, "texto": {"titular": "Title"},
                                 "componentes": [{"tipo": "army.advance", "ancla": "word", "parametros": {}}]},
    }]}}
    example = translate_scene_limits_from_backend("atlas-en-movimiento", limits)["scene_plan_example"]
    assert example["places"] == {"A": [1, 2]}
    assert example["segments"][0]["plan"]["text"]["headline"] == "Title"
    assert example["segments"][0]["plan"]["components"][0]["type"] == "army.advance"


def test_scene_instructions_translate_structured_context_and_keep_prose_and_private_design_key():
    response = {
        "_design_key": "rough",
        "instrucciones": "Redacción en español del adaptador, que se conserva intacta.",
        "limites": {"formato": {"planos": [{"tipo": "rough.introv1", "segundo": 0, "parametros": {"text": "TÍTULO"}}]}},
        "segmentos": [{"segmento": "s01", "texto_guion": "Un texto hablado", "transcripcion": "Un texto"}],
        "duracion_s": 34.5,
        "pregunta_final": "¿Qué sigue?",
        "imagenes_disponibles": ["foto-1"],
    }
    public = translate_scene_instructions_from_backend("rough", response)
    assert public["_design_key"] == "rough"
    assert public["instrucciones"] == response["instrucciones"]
    assert public["limites"]["scene_plan_example"] == {
        "shots": [{"type": "rough.introv1", "second": 0, "parameters": {"text": "TÍTULO"}}]
    }
    assert public["segmentos"] == [{"segment_id": "s01", "script_text": "Un texto hablado", "transcript": "Un texto"}]
    assert public["duracion_s"] == 34.5
    assert public["pregunta_final"] == "¿Qué sigue?"
    assert public["imagenes_disponibles"] == ["foto-1"]


def test_satellite_maps_scene_context_uses_the_actual_transcript_hint_shape():
    response = {
        "transcripcion": [{"segmento": "s01", "inicio_s": 0, "texto": "Guion breve"}],
        "duracion_s": 20,
    }
    public = translate_scene_instructions_from_backend("mapas-satelitales", response)
    assert public["transcripcion"] == [{"segment_id": "s01", "start_seconds": 0, "text": "Guion breve"}]


def test_translation_rejects_ambiguous_or_wrong_shapes_and_unknown_designs():
    with pytest.raises(SceneTranslationError, match="colliding fields"):
        translate_scene_to_backend("atlas-en-movimiento", {"places": {}, "lugares": {}})
    with pytest.raises(SceneTranslationError, match="must be an array"):
        translate_scene_to_backend("rough", {"shots": {"type": "rough.photo"}})
    with pytest.raises(SceneTranslationError, match="No explicit"):
        translate_scene_to_backend("unregistered-design", {})
    assert not supports_scene_translation("unregistered-design")


def test_atlas_neon_translates_shots_without_changing_native_parameters():
    public = {"shots": [{"type": "atlas.country", "anchor": "Germany", "parameters": {"country": "Germany"}}]}
    backend = {"planos": [{"tipo": "atlas.country", "ancla": "Germany", "parametros": {"country": "Germany"}}]}
    assert supports_scene_translation("atlas")
    assert translate_scene_to_backend("atlas", public) == backend
    assert translate_scene_from_backend("atlas", backend) == public
