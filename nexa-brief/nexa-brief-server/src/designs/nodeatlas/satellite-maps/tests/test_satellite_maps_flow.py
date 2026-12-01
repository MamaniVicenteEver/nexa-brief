"""Pruebas del adaptador candidato sin render, productor ni llamadas externas."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.config.settings import BASE_DIR, settings
from src.core.agente.designs import mapas_satelitales as adapter
from importlib import import_module

catalog_module = import_module(f'{adapter.__name__}.catalog')
scene_module = import_module(f'{adapter.__name__}.scenes')
runtime_module = import_module(f'{adapter.__name__}.runtime')

SERVER = BASE_DIR


def _entry(ident, params=None, *, data=None, example=None):
    return SimpleNamespace(
        id=ident, name=ident, label=ident, summary="Descripción de la pieza", tags=["mapa"],
        params=params or {}, data=data or {}, example=example or {}, appearance={"size": 28}, section="components",
    )


def _catalog_entries():
    time = {"type": "number|string", "default": None, "doc": "Ancla", "required": True}
    fill = _entry("map.layer.fill", {
        "t": time, "type": {"type": "string", "default": "fill", "required": False},
        "region": {"type": "string", "required": True, "default": None, "doc": "Región"},
        "color": {"type": "string", "default": "#e3122a", "required": False, "doc": "Color"},
    }, example={"type": "fill", "region": "Bolivia"})
    photo = _entry("map.layer.photo", {
        "t": time, "src": {"type": "string", "required": True, "default": None, "doc": "Id"},
        "at": {"type": "string|array", "required": True, "default": None, "doc": "Lugar"},
    })
    camera = _entry("map.camera.key", {
        "t": time, "focus": {"type": "string|array", "required": False, "default": None, "doc": "Lugar"},
        "dur": {"type": "number", "required": False, "default": 2.4, "doc": "Duración"},
    })
    place = _entry("map.place", {
        "place": {"type": "string|array", "required": True, "default": None, "doc": "Lugar"},
    })
    region = _entry("map.region", {"poly": {"type": "array", "required": False, "default": None, "doc": "Polígono"}})
    intro = _entry("proto.intro", {"style": {"type": "enum", "required": False, "options": ["v1", "v2"], "default": "v1"},
                                   "text": {"type": "string", "required": False, "default": ""}})
    captions = _entry("proto.captions", {"enabled": {"type": "bool", "required": False, "default": True}})
    return [fill, photo, camera, place, region, intro, captions]


class Showcase:
    def __init__(self, entries=None):
        self.entries = entries or _catalog_entries()
        self.style_calls = []

    def styles(self, design):
        assert design == adapter.DESIGN
        return {"default": "dynamic", "styles": [{"id": "documentary", "name": "Documentary"},
                                                     {"id": "dynamic", "name": "Dynamic"}]}

    def catalog(self, design, style, format="16x9"):
        assert design == adapter.DESIGN
        assert style in {"dynamic", "documentary"}
        assert format == "16x9"
        return SimpleNamespace(entries=self.entries, estilo_revision="rev-test")

    def style(self, design, style, format="16x9"):
        self.style_calls.append((design, style, format))
        return {"tokens": {"layers": True, "revision": "rev-test"}, "revision": "style-test"}


@pytest.fixture
def showcase(monkeypatch):
    fake = Showcase()
    monkeypatch.setattr(catalog_module, "_showcase", lambda: fake)
    monkeypatch.setattr(runtime_module, "_showcase", lambda: fake)
    monkeypatch.setattr(scene_module, "_showcase", lambda: fake)
    return fake


@pytest.fixture
def episode(tmp_path):
    root = tmp_path / "ep"
    (root / "assets/media").mkdir(parents=True)
    (root / "assets/script.json").write_text(json.dumps({"segments": [
        {"id": "s01", "text": "En 1879 avanzó el ejército."},
        {"id": "s02", "text": "La frontera cambió en el desierto."},
        {"id": "s03", "text": "La ruta conectó el puerto."},
    ]}), encoding="utf-8")
    (root / "assets/lyrics.json").write_text(json.dumps({"segments": [{"words": [
        {"word": "En", "start": 0, "end": 0.2}, {"word": "1879", "start": 0.2, "end": 0.6},
        {"word": "avanzó", "start": 0.6, "end": 1}, {"word": "el", "start": 1, "end": 1.1},
        {"word": "ejército.", "start": 1.1, "end": 1.6}, {"word": "La", "start": 2, "end": 2.2},
        {"word": "frontera", "start": 2.2, "end": 2.8}, {"word": "cambió", "start": 2.8, "end": 3.2},
        {"word": "en", "start": 3.2, "end": 3.4}, {"word": "el", "start": 3.4, "end": 3.6},
        {"word": "desierto.", "start": 3.6, "end": 4.2}, {"word": "La", "start": 5, "end": 5.2},
        {"word": "ruta", "start": 5.2, "end": 5.7}, {"word": "conectó", "start": 5.7, "end": 6.1},
        {"word": "el", "start": 6.1, "end": 6.2}, {"word": "puerto.", "start": 6.2, "end": 6.8},
    ]}], "metadata": {"duration": 7}}), encoding="utf-8")
    return root


def _plan():
    return {
        "lugares": {"Hito": [-67.0, -22.9]},
        "regiones": {"Área": {"poly": [[-70.2, -21.5], [-67.5, -21.5], [-67.5, -24.5]]}},
        "intro": {"pieza": "proto.intro", "parametros": {"style": "v1", "text": "UN GIRO EN EL MAPA"}},
        "captions": {"pieza": "proto.captions", "parametros": {"enabled": True}},
        "segmentos": [
            {"id": "s01", "camara": [{"ancla": "@1879", "campos": {"focus": ["Bolivia"], "dur": 2.4}}],
             "capas": [{"pieza": "map.layer.fill", "ancla": "@1879", "parametros": {"region": "Bolivia", "color": "#e3122a"}}]},
            {"id": "s02", "camara": [], "capas": []},
            {"id": "s03", "camara": [], "capas": []},
        ],
    }


def _write_license_record(root, ident="abaroa", license_name="CC BY 4.0"):
    media = root / "assets/media" / f"{ident}.jpg"
    media.parent.mkdir(parents=True, exist_ok=True)
    media.write_bytes(b"image-placeholder")
    record = {"id": ident, "archivo": f"assets/media/{ident}.jpg", "muestra": "Fotografía de archivo",
              "licencia": license_name, "credito": "Autor de prueba", "url": "https://example.test/image.jpg"}
    manifest = root / "licencias.json"
    known = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {"medios": []}
    known["medios"] = [row for row in known["medios"] if row.get("id") != ident] + [record]
    manifest.write_text(json.dumps(known, ensure_ascii=False), encoding="utf-8")


def test_style_listing_and_capabilities_are_read_from_showcase(showcase):
    assert adapter.styles() == showcase.styles(adapter.DESIGN)
    caps = adapter.capabilities("documentary")
    assert caps["estilo"] == "documentary"
    assert {row["pieza"] for row in caps["piezas"]} >= {"map.layer.fill", "map.camera.key", "proto.intro"}
    assert "source" not in json.dumps(caps, ensure_ascii=False)


def test_assemble_builds_native_scene_and_validates_it(monkeypatch, showcase, episode):
    from src.core.showcase import prepare

    monkeypatch.setattr(prepare, "prepare_scene", lambda service, design, **kwargs: {
        "scene": {**kwargs["scene"], "estiloRevision": "rev-test"}, "config": kwargs["config"]
    })
    out = adapter.assemble(episode, {"estilo": "dynamic"}, _plan())
    assert out["version"] == 1 and out["estiloRevision"] == "rev-test"
    assert out["camera"] == [{"t": 0.2, "focus": ["Bolivia"], "dur": 2.4}]
    assert out["layers"][0] == {"type": "fill", "t": 0.2, "region": "Bolivia", "color": "#e3122a"}
    assert out["places"]["Hito"] == [-67.0, -22.9]
    assert out["regions"]["Área"]["poly"]
    assert out["intro"]["text"] == "UN GIRO EN EL MAPA"
    assert out["captions"]["enabled"] is True


def test_photo_layer_resolves_an_accepted_media_id(monkeypatch, showcase, episode):
    from src.core.showcase import prepare

    photo = episode / "assets/media/abaroa.jpg"
    photo.write_bytes(b"image-placeholder")
    _write_license_record(episode, "abaroa")
    monkeypatch.setattr(prepare, "prepare_scene", lambda service, design, **kwargs: {"scene": kwargs["scene"]})
    plan = _plan()
    plan["segmentos"][0]["capas"].append({
        "pieza": "map.layer.photo", "ancla": "@1879", "parametros": {"src": "abaroa", "at": "Hito"},
    })
    out = adapter.assemble(episode, {"estilo": "dynamic"}, plan)
    assert out["layers"][1]["src"] == "assets/media/abaroa.jpg"


def test_segment_anchors_resolve_local_occurrences_and_end_offsets(monkeypatch, showcase, episode):
    from src.core.showcase import prepare

    monkeypatch.setattr(prepare, "prepare_scene", lambda service, design, **kwargs: {"scene": kwargs["scene"]})
    script = {"segments": [
        {"id": "s01", "text": "La frontera apareció."},
        {"id": "s02", "text": "La frontera avanzó y la frontera retrocedió."},
        {"id": "s03", "text": "La ruta conectó el puerto."},
    ]}
    (episode / "assets/script.json").write_text(json.dumps(script), encoding="utf-8")
    words = [
        {"word": "La", "start": 0, "end": 0.2},
        {"word": "frontera", "start": 0.2, "end": 0.6},
        {"word": "apareció.", "start": 0.6, "end": 1.0},
        {"word": "La", "start": 2.0, "end": 2.1},
        {"word": "frontera", "start": 2.1, "end": 2.4},
        {"word": "avanzó", "start": 2.4, "end": 2.7},
        {"word": "y", "start": 2.7, "end": 2.8},
        {"word": "la", "start": 2.8, "end": 2.9},
        {"word": "frontera", "start": 2.9, "end": 3.3},
        {"word": "retrocedió.", "start": 3.3, "end": 3.7},
        {"word": "La", "start": 4.2, "end": 4.3},
        {"word": "ruta", "start": 4.3, "end": 4.6},
        {"word": "conectó", "start": 4.6, "end": 4.9},
        {"word": "el", "start": 4.9, "end": 5.0},
        {"word": "puerto.", "start": 5.0, "end": 5.4},
    ]
    (episode / "assets/lyrics.json").write_text(json.dumps({"segments": [{"words": words}]}), encoding="utf-8")

    plan = _plan()
    plan["segmentos"] = [
        {"id": "s01", "camara": [], "capas": []},
        {"id": "s02",
         "camara": [{"ancla": "@la frontera#2", "campos": {"focus": ["Bolivia"]}}],
         "capas": [{"pieza": "map.layer.fill", "ancla": "@la frontera",
                    "salida": "@frontera#2:end+0.2",
                    "parametros": {"region": "Bolivia", "color": "#e3122a"}}]},
        {"id": "s03", "camara": [], "capas": []},
    ]

    out = adapter.assemble(episode, {"estilo": "dynamic"}, plan)

    assert out["camera"][0]["t"] == 2.8
    assert out["layers"][0]["t"] == 2.0
    assert out["layers"][0]["out"] == 3.5


@pytest.mark.parametrize("mutate,field,problem", [
    (lambda p: p["segmentos"][0]["capas"].append({"pieza": "no-existe", "ancla": "@1879", "parametros": {}}), "pieza", "not available"),
    (lambda p: p["segmentos"][0]["capas"][0]["parametros"].update({"misterio": 1}), "misterio", "not allowed"),
    (lambda p: p["segmentos"][0]["capas"][0].update({"ancla": "@frase ausente"}), "ancla", "does not appear"),
    (lambda p: p["segmentos"][0]["capas"][0].update({"ancla": "@desierto"}), "ancla", "does not appear"),
    (lambda p: p["segmentos"].pop(), "segmentos", "one plan per segment"),
    (lambda p: p["segmentos"][0].update({"id": "s03"}), "segmentos", "preserve order"),
])
def test_invalid_scene_plans_are_rejected(monkeypatch, showcase, episode, mutate, field, problem):
    from src.core.showcase import prepare

    monkeypatch.setattr(prepare, "prepare_scene", lambda service, design, **kwargs: {"scene": kwargs["scene"]})
    plan = _plan()
    mutate(plan)
    with pytest.raises(adapter.StageError) as raised:
        adapter.assemble(episode, {"estilo": "dynamic"}, plan)
    assert any(field in row["campo"] and problem in row["problema"] for row in raised.value.fields)


def test_unknown_style_is_rejected(monkeypatch, showcase):
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter.capabilities("inventado")


def test_duration_and_media_limits_are_explicit():
    assert adapter.durations() == {"prueba_corta_min": [2, 2], "normal_min": [5, 30]}
    assert adapter.plan_request(2) == (2, True, [])
    assert adapter.plan_request(5) == (5, False, [])
    assert adapter.plan_request(30) == (30, False, [])
    assert adapter.plan_request(4)[2]
    limits = adapter.media_limits()
    assert (limits["imagenes_min"], limits["imagenes_max"], limits["imagenes_por_llamada"]) == (1, 24, 12)
    assert limits["clips_max"] == limits["clips_por_llamada"] == 0
    assert adapter.media_complete({}, 1, 0) is True
    assert adapter.media_complete({}, 24, 0) is True
    assert adapter.media_complete({}, 25, 0) is False
    assert adapter.media_complete({}, 1, 1) is False


def test_docs_are_available_for_every_agent_stage(monkeypatch):
    monkeypatch.setattr(adapter, "kit", lambda: settings.templates_dir / "nodeatlas/mapas-satelitales/_mapas")
    for stage in ("investigacion", "guion", "medios", "escenas"):
        result = adapter._docs(stage)
        assert result and "#" in result
        assert not result.startswith("[English guidance requires an update")
    assert "Geography" in adapter._docs("escenas")


def test_real_showcase_catalog_has_no_internal_leaks_for_both_styles(monkeypatch):
    from src.core.agente.designs import docs

    actual = adapter._native().service()
    monkeypatch.setattr(catalog_module, "_showcase", lambda: actual)
    monkeypatch.setattr(scene_module, "_showcase", lambda: actual)
    monkeypatch.setattr(adapter, "kit", lambda: settings.templates_dir / "nodeatlas/mapas-satelitales/_mapas")
    for style in ("documentary", "dynamic"):
        text = json.dumps(adapter.brief({"topic": "Prueba cartográfica", "estilo": style}, "escenas"), ensure_ascii=False)
        assert docs.INTERNAL.search(text) is None
        assert "map.layer.fill" in text and "proto.intro" in text
        assert "map.satellite" in text and "proto.media-window" in text
        for forbidden in ("assets/", "source", "explainer-kit", "preview_url", "scene.json"):
            assert forbidden not in text


@pytest.mark.parametrize("style", ["documentary", "dynamic"])
def test_real_showcase_prepares_scene_for_each_style(monkeypatch, episode, style):
    from src.core.showcase.prepare import prepare_scene

    actual = adapter._native().service()
    monkeypatch.setattr(catalog_module, "_showcase", lambda: actual)
    monkeypatch.setattr(scene_module, "_showcase", lambda: actual)
    out = adapter.assemble(episode, {"estilo": style}, _plan())
    assert out["estilo"] == style
    assert out["camera"][0]["t"] == 0.2
    assert out["layers"][0]["type"] == "fill"
    assert out["intro"]["text"] == "UN GIRO EN EL MAPA"
    for format_id in adapter.REVIEW_FORMATS:
        prepared = prepare_scene(actual, adapter.DESIGN, estilo=style, scene=out,
                                 config={"configs": [{"design": adapter.DESIGN, "estilo": style}]},
                                 format=format_id)
        assert prepared["scene"]["estilo"] == style


@pytest.mark.parametrize("style", ["documentary", "dynamic"])
def test_real_showcase_accepts_satellite_and_media_window_inputs(monkeypatch, episode, style):
    actual = adapter._native().service()
    monkeypatch.setattr(catalog_module, "_showcase", lambda: actual)
    monkeypatch.setattr(scene_module, "_showcase", lambda: actual)
    _write_license_record(episode, "satellite")
    (episode / "work").mkdir(exist_ok=True)
    (episode / "assets/song.mp3").write_bytes(b"audio-placeholder")
    original_config = {"configs": [{"design": adapter.DESIGN, "estilo": style,
                                     "narrative_id": "narrative_cinematica_v1"}]}
    (episode / "assets/config.json").write_text(json.dumps(original_config), encoding="utf-8")
    plan = _plan()
    plan["satelites"] = [{"pieza": "map.satellite", "parametros": {
        "id": "satellite", "bounds": [-70.0, -66.0, -25.0, -17.0]}}]
    plan["ventanas"] = {"pieza": "proto.media-window", "parametros": {"items": [{
        "id": "satellite", "at": "@frontera cambió:end+0.2", "dur": 4, "kind": "photo",
        "aspect": "4:5", "caption": "Frontera histórica"}]}}
    rec = {"agente_audio": "ready", "estilo": style, "video_id": "ep", "narrative_id": "narrative_cinematica_v1"}
    monkeypatch.setattr(scene_module, "root_of", lambda _producer, _rec: episode)

    async def start_post(_producer, _rec, _root, *, duration):
        assert duration == 7

    monkeypatch.setattr(adapter.flow, "start_post", start_post)
    result = asyncio.run(adapter.deliver_scene(object(), rec, plan))
    scene = json.loads((episode / "assets/scene.json").read_text(encoding="utf-8"))
    overlays = json.loads((episode / "assets/overlays.json").read_text(encoding="utf-8"))
    config = json.loads((episode / "assets/config.json").read_text(encoding="utf-8"))
    assert result["etapa"] == "revision"
    assert scene["sat"] == [{"src": "assets/media/satellite.jpg", "bounds": [-70.0, -66.0, -25.0, -17.0]}]
    assert overlays["items"][0]["src"] == "assets/media/satellite.jpg"
    assert overlays["items"][0]["credit"] == "Autor de prueba · CC BY 4.0"
    assert overlays["items"][0]["kind"] == "photo"
    assert overlays["items"][0]["at"] == "@frontera cambió:end+0.2"
    assert config["configs"][0]["overlaysUrl"] == "assets/overlays.json"
    assert config["configs"][0]["narrative_id"] == "narrative_cinematica_v1"


def test_satellite_and_window_inputs_reject_unsafe_values(monkeypatch, episode):
    actual = adapter._native().service()
    monkeypatch.setattr(catalog_module, "_showcase", lambda: actual)
    monkeypatch.setattr(scene_module, "_showcase", lambda: actual)
    _write_license_record(episode, "unlicensed", "CC BY-NC 4.0")
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter._media_windows(episode, adapter._catalog("dynamic"), {"pieza": "proto.media-window", "parametros": {
            "items": [{"id": "unlicensed", "at": "@frontera cambió", "dur": 4}]}})
    _write_license_record(episode, "satellite")
    plan = _plan()
    plan["satelites"] = [{"pieza": "map.satellite", "parametros": {
        "id": "satellite", "bounds": [-70.0, -66.0, -30.0, -30.0]}}]
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter.assemble(episode, {"estilo": "dynamic"}, plan)
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter._media_windows(episode, adapter._catalog("dynamic"), {"pieza": "proto.media-window", "parametros": {
            "items": [{"id": "satellite", "at": "@frontera cambió", "dur": 4, "kind": "video"}]}})


def test_media_window_counts_and_parameter_bounds_are_enforced(monkeypatch, episode):
    actual = adapter._native().service()
    monkeypatch.setattr(catalog_module, "_showcase", lambda: actual)
    monkeypatch.setattr(scene_module, "_showcase", lambda: actual)
    _write_license_record(episode, "image-001")
    catalog = adapter._catalog("dynamic")
    too_many = {"pieza": "proto.media-window", "parametros": {"items": [{} for _ in range(25)]}}
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter._media_windows(episode, catalog, too_many)
    bad_defaults = {"pieza": "proto.media-window", "parametros": {"opacity": 1.1}}
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter._media_windows(episode, catalog, bad_defaults)
    bad_duration = {"pieza": "proto.media-window", "parametros": {"items": [
        {"id": "image-001", "at": "@frontera cambió", "dur": 30.1}]}}
    with pytest.raises(adapter.StageError, match="ERR_INVALID_INPUT"):
        adapter._media_windows(episode, catalog, bad_duration)


def test_agent_brief_uses_english_guidance_without_internal_paths(monkeypatch, showcase):
    monkeypatch.setattr(adapter, "kit", lambda: settings.templates_dir / "nodeatlas/mapas-satelitales/_mapas")
    result = adapter.brief({"topic": "Prueba cartográfica", "description": "Dos regiones", "estilo": "dynamic"}, "escenas")
    text = json.dumps(result, ensure_ascii=False)
    assert "exact transcript phrase" in text and "map.layer.fill" in text
    for forbidden in ("assets/", "work/", "explainer-kit", "kit.py", "_tools/", "scene.json"):
        assert forbidden not in text


def test_create_forwards_selected_style_to_shared_producer(monkeypatch, tmp_path):
    class Producer:
        def __init__(self):
            self.submitted = None
            self.prepared = None

        async def submit(self, **kwargs):
            self.submitted = kwargs
            return {"production_id": "p1", "video_id": "v1"}

        def _root(self, rec):
            return tmp_path

        def _prepare_video(self, rec, root):
            self.prepared = root

    async def open_record(producer, rec):
        return {**rec, "design": adapter.DESIGN, "estilo": "documentary", "style_revision": "r1"}

    fake_producer = Producer()
    root = tmp_path / "v1"
    monkeypatch.setattr(adapter.flow, "open_record", open_record)
    monkeypatch.setattr(runtime_module, "root_of", lambda producer, rec: root)
    monkeypatch.setattr(runtime_module, "_native", lambda: SimpleNamespace(scaffold=lambda rec, path: path.mkdir(parents=True)))
    result = asyncio.run(adapter.create(fake_producer, category="node_atlas", design=adapter.DESIGN,
                                        topic="Prueba", description="", minutes=5, short=False,
                                        character=None, style="documentary"))
    assert fake_producer.submitted["estilo"] == "documentary"
    assert fake_producer.submitted["category_path"] == "node_atlas"
    assert result["style_revision"] == "r1" and fake_producer.prepared == root


@pytest.mark.skipif(SERVER is None, reason="requiere el checkout actual del productor MCP")
def test_flow_module_is_loaded_from_the_requested_overlay():
    assert Path(adapter.flow.__file__).resolve().is_relative_to(SERVER.resolve())


@pytest.mark.skipif(SERVER is None, reason="requiere el checkout actual del productor MCP")
def test_audio_to_media_waits_for_voice_then_claims_background_media(monkeypatch):
    from src.core import task_ownership

    record = {"production_id": "map-background-test", "agente_stage": "guion",
              "agente_wait": "input", "agente_audio": "none", "state": "incomplete"}

    class Producer:
        def get(self, _production_id):
            return dict(record)

        async def _update(self, _production_id, **patch):
            record.update(patch)

    producer = Producer()

    async def launch_audio(_producer, _production_id, **patch):
        record.update(patch)

    class ClaimedTask:
        def cancel(self):
            pass

        def add_done_callback(self, callback):
            self.callback = callback

    monkeypatch.setattr(adapter.flow, "launch_audio", launch_audio)
    monkeypatch.setattr(task_ownership, "start_owned_task", lambda _kind, _id, _factory: ClaimedTask())
    assert adapter.BACKGROUND_MEDIA is True
    started = asyncio.run(adapter.flow.start_audio(producer, record))
    assert started == {"etapa": "medios", "voz": "en proceso"}
    assert adapter.flow.public_status(record)["etapa"] == "voz"
    with pytest.raises(adapter.StageError, match="ERR_WRONG_STAGE"):
        asyncio.run(adapter.flow.start_media(producer, record, [{"id": "image-001"}], []))

    record.update(agente_audio="ready", agente_stage="medios", agente_wait="input")
    assert adapter.flow.public_status(record)["siguiente"] == "entregar_medios"
    result = asyncio.run(adapter.flow.start_media(producer, record, [{"id": "image-001"}], []))
    assert result["estado"] == "processing"
    assert record["agente_media"] == record["agente_wait"] == "running"
    adapter.flow._MEDIA_TASKS.pop(record["production_id"], None)


@pytest.mark.skipif(SERVER is None, reason="requiere el checkout actual del productor MCP")
def test_short_script_passes_real_narrative_and_producer_validation(monkeypatch, tmp_path):
    from src.core.explainer import native_production, narrative
    from src.core.explainer.producer import _validate_script

    story = narrative.get_service().resolve("node_atlas", None)
    assert story.id == "narrative_cinematica_v1"
    root = tmp_path / "episode"
    rec = {"design": adapter.DESIGN, "estilo": "dynamic", "style_revision": "revision-test",
           "target_minutes": 2, "short_test": True, "topic": "Prueba", "narrative_id": story.id,
           "video_id": "episode"}
    native_production.scaffold(rec, root)
    script = json.loads((root / "assets/script.json").read_text(encoding="utf-8"))
    script.update(target_minutes=2, format="short_preparation")
    (root / "assets/script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    config = json.loads((root / "assets/config.json").read_text(encoding="utf-8"))
    config["configs"][0]["narrative_id"] = story.id
    (root / "assets/config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    act_order = story.checks.order
    tones = {act_id: (story.voice.allowed_tones.get(act_id) or ["informativo"])[0] for act_id in act_order}
    intensities = {"gancho": 0.95, "contexto": 0.5, "escalada": 0.8, "giro": 0.55,
                   "climax": 1.0, "consecuencia": 0.3, "pregunta": 0.5}
    texts = [
        "La línea del desierto quedó expuesta cuando las tropas cruzaron hacia el litoral antes de que una negociación pudiera frenar el avance militar.",
        "Bolivia y Chile disputaban el territorio costero, donde el control de los puertos afectaba el comercio y las decisiones de ambos gobiernos.",
        "Los caminos y las distancias complicaron la respuesta, mientras las tropas avanzaban entre poblaciones aisladas y recursos limitados.",
        "La campaña que parecía concentrarse en una ciudad se extendió por el desierto y alteró el equilibrio de fuerzas en la región.",
        "El control de las rutas costeras definió la siguiente fase, y cada movimiento dejó a las comunidades más lejos de una solución inmediata.",
        "La guerra cambió el acceso al litoral y sus efectos continuaron después de los combates, en la economía y en la memoria de ambos países.",
        "Cuando un mapa cambia por una decisión política y militar, ¿quién conserva el recuerdo de las comunidades que vivían en esa frontera?",
    ]
    segments = []
    for i, act_id in enumerate(act_order):
        segments.append({"id": f"s{i + 1:02d}", "text": texts[i], "act": act_id,
                         "tone": tones[act_id], "intensity": intensities.get(act_id, 0.5)})
    segments[-1]["on_screen_question"] = "¿Quién recuerda a las comunidades de esa frontera?"
    joined_words = sum(len(row["text"].split()) for row in segments)
    if joined_words < 230:
        segments[-2]["text"] += " La región cambió para siempre." * ((230 - joined_words + 4) // 5)

    class Producer:
        def _root(self, record):
            return tmp_path

    async def start_audio(_producer, _rec):
        return {"etapa": "voz"}

    monkeypatch.setattr(adapter.flow, "start_audio", start_audio)
    result = asyncio.run(adapter.deliver_script(Producer(), rec, segments))
    assert result["etapa"] == "voz"
    assert _validate_script(root, story.id, 2) == []


@pytest.mark.asyncio
async def test_scene_rejects_changed_style_revision_before_writing(monkeypatch, tmp_path):
    from src.core.agente.flow import StageError
    monkeypatch.setattr(scene_module, 'root_of', lambda *_: tmp_path)
    monkeypatch.setattr(scene_module, '_showcase', lambda: SimpleNamespace(style=lambda *_a, **_k: {'revision': 'new'}))
    with pytest.raises(StageError) as err:
        await adapter.deliver_scene(object(), {'agente_audio': 'ready', 'estilo': 'dynamic', 'style_revision': 'old'}, {})
    assert err.value.fields[0]['campo'] == 'estilo'
    assert not (tmp_path / 'assets').exists()
