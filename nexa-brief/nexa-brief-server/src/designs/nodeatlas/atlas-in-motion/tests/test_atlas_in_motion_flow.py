import json
from importlib import import_module
from types import SimpleNamespace

import pytest

from src.config.settings import BASE_DIR, settings
from src.core.agent.registry import packages
from src.core.agente import flow
from src.core.agente.flow import StageError

adapter = packages(settings.templates_dir)["atlas-en-movimiento"].load_adapter()
catalog = import_module(f"{adapter.__name__}.catalog")
runtime = import_module(f"{adapter.__name__}.runtime")
script_module = import_module(f"{adapter.__name__}.script")
instructions = import_module(f"{adapter.__name__}.instructions")
scenes = import_module(f"{adapter.__name__}.scenes")
publication_adapter = import_module(f"{adapter.__name__}.publication")


def test_duration_plan_rejects_non_finite_and_boolean_values():
    assert adapter.plan_request(2)[1] is True
    assert adapter.plan_request(3)[1] is False
    for value in (True, float("nan"), float("inf"), 2.5, 31):
        assert adapter.plan_request(value)[2]


def test_style_list_is_read_from_showcase(monkeypatch):
    expected = {"default": "v4-atlas", "styles": [{"id": "future-style", "name": "Future Style"}]}

    class Service:
        def styles(self, design):
            assert design == adapter.DESIGN
            return expected

    monkeypatch.setattr(runtime, "_service", lambda: Service())
    assert adapter.styles() == expected


def test_tone_contract_treats_empty_list_as_unrestricted():
    assert script_module._tone_is_allowed("sereno", {"tonos": []})
    assert script_module._tone_is_allowed("intriga", {"tonos": ["intriga", "suspenso"]})
    assert not script_module._tone_is_allowed("sereno", {"tonos": ["intriga", "suspenso"]})


@pytest.mark.asyncio
async def test_default_narrative_accepts_complete_script_and_preserves_screen_question(monkeypatch, tmp_path):
    from src.core.explainer import narrative

    story = narrative.get_service().resolve("node_atlas", None)
    assert story is not None and story.id == "narrative_cinematica_v1"
    root = tmp_path / "episode"
    assets = root / "assets"
    assets.mkdir(parents=True)
    script_path = assets / "script.json"
    script_path.write_text(json.dumps({
        "title": "La ruta del río", "design": adapter.DESIGN, "target_minutes": 2,
        "format": "short_preparation",
        "segments": [], "escena": {},
    }), encoding="utf-8")
    (root / "research.md").write_text(
        "| F01 | Hecho verificado | https://example.org/source |\n", encoding="utf-8")
    (root / "research.json").write_text(json.dumps({"sources": [
        {"url": "https://example.org/source"},
    ]}), encoding="utf-8")
    (assets / "config.json").write_text(json.dumps({"configs": [{
        "design": adapter.DESIGN, "narrative_id": story.id,
    }]}), encoding="utf-8")
    texts = [
        "La alarma sonó antes del amanecer. En la costa, los equipos cerraron el paso cuando el nivel del río empezó a subir. La primera decisión parecía temporal, pero aisló a varias comunidades. ¿Quién podía abrir la ruta a tiempo?",
        "Para entender el problema, miremos el valle y los caminos que siguen el curso del río. La carretera principal cruza tres puentes; si el agua cubre el primero, el tránsito se desvía por una vía estrecha al este.",
        "La lluvia persistió y el caudal avanzó sobre las marcas de seguridad. Los equipos reforzaron los accesos y comunicaron cierres en cada cruce. Cada minuto reducía las opciones para llevar suministros por tierra a los barrios aislados.",
        "Entonces apareció el dato que cambió la respuesta: el puente oriental seguía transitable, aunque no podía recibir camiones pesados. La prioridad dejó de ser reabrir toda la ruta y pasó a organizar vehículos pequeños y turnos.",
        "El equipo movió alimentos y medicinas por el corredor abierto. Al separar el transporte por tamaño, mantuvo el acceso a los centros de atención y evitó que la fila bloqueara el paso seguro. La decisión resolvió la urgencia.",
        "Quedaron familias con viajes más largos y negocios con menos entregas. La señalización ayudó a ordenar los desvíos, pero el trayecto siguió dependiendo del nivel del río y de la revisión de puentes.",
        "Cuando el agua baje, el corredor volverá a ser una ruta común. Hasta entonces, cada cruce necesita una evaluación antes de abrirse. ¿Qué debe pesar más en la próxima decisión: rapidez, seguridad o acceso para todos?",
    ]
    acts = story.checks.required_acts
    tones = ["intriga", "sereno", "tensión", "sereno", "clímax", "peso", "cercano"]
    intensities = [0.8, 0.5, 0.8, 0.5, 0.95, 0.3, 0.5]
    segments = [{"id": f"s{index:02d}", "text": text, "act": act, "tone": tone,
                 "intensity": intensity}
                for index, (text, act, tone, intensity) in enumerate(zip(texts, acts, tones, intensities), start=1)]
    segments[-1]["on_screen_question"] = "¿Qué debe pesar más: rapidez, seguridad o acceso para todos?"
    segments[0]["claim_ids"] = ["F01"]

    class Producer:
        def _root(self, _rec):
            return tmp_path

    async def start_audio(_producer, _rec):
        return {"etapa": "medios", "voz": "en proceso"}

    monkeypatch.setattr(flow, "start_audio", start_audio)
    rec = {"video_id": "episode", "topic": "La ruta del río", "narrative_id": story.id,
           "target_minutes": 2, "short_test": True}
    brief = adapter.brief(rec, "guion", root)
    assert brief["limites"]["pregunta_en_pantalla"]["campo"] == "on_screen_question"
    assert brief["limites"]["pregunta_en_pantalla"]["max_palabras"] == 10
    assert brief["limites"]["claim_ids"]["ids_disponibles"] == ["F01"]
    result = await adapter.deliver_script(Producer(), rec, segments)
    assert result["etapa"] == "medios"
    stored = json.loads(script_path.read_text(encoding="utf-8"))
    assert stored["segments"][-1]["on_screen_question"] == segments[-1]["on_screen_question"]
    assert stored["segments"][0]["claim_ids"] == ["F01"]

    invalid_segments = [dict(row) for row in segments]
    invalid_segments[0]["claim_ids"] = ["F404"]
    previous = script_path.read_bytes()
    with pytest.raises(StageError) as raised:
        await adapter.deliver_script(Producer(), rec, invalid_segments)
    assert any("F404" in field["problema"] for field in raised.value.fields)
    assert script_path.read_bytes() == previous


def test_mcp_stage_docs_exist_and_are_filtered_for_public_use(monkeypatch):
    import src.core.agente.designs.docs as docs
    monkeypatch.setattr(settings, "templates_dir", BASE_DIR / "src" / "templates")

    for stage in ("investigacion", "medios", "guion", "escenas"):
        result = instructions._docs(stage)
        assert result
        assert not result.startswith("[English guidance requires an update")
        assert not docs.INTERNAL.search(result)
    assert "tone" in instructions._docs("guion").lower()
    assert "transcript" in instructions._docs("escenas").lower()


def test_changed_source_guidance_is_not_silently_replaced_with_stale_translation():
    from src.core.agente.designs.english_guidance import translate_guidance
    changed = "Regla nueva del documento de origen."
    result = translate_guidance("atlas-en-movimiento", "guion", changed)
    assert result.startswith("[English guidance requires an update") and result.endswith(changed)


@pytest.mark.asyncio
async def test_publication_hooks_delegate_to_shared_atlas_contract(monkeypatch, tmp_path):
    from src.core.agente.designs import atlas_publication

    rec = {"design": adapter.DESIGN}
    expected_brief = {"etapa": "publicacion"}
    expected_result = {"etapa": "revision"}
    effective_rules = object()
    monkeypatch.setattr(publication_adapter, "_rules", lambda *_: effective_rules)
    monkeypatch.setattr(publication_adapter, "root_of", lambda *_: tmp_path)
    monkeypatch.setattr(atlas_publication, "brief", lambda received, root, *, strategies: (
        received, root, expected_brief if strategies is effective_rules else None,
    ))

    async def deliver(_producer, received, body, *, strategies):
        assert strategies is effective_rules
        return {"record": received, "body": body, **expected_result}

    monkeypatch.setattr(atlas_publication, "deliver", deliver)
    assert adapter.PUBLISHES_BY_STAGE is True
    assert adapter.THUMBNAIL_FAMILY == "atlas"
    assert adapter.STRICT_REVIEW is True
    assert adapter.REVIEW_FORMATS == ("16x9", "9x16")
    assert adapter.BACKGROUND_MEDIA is True
    assert adapter.brief_publication(rec, tmp_path) == (rec, tmp_path, expected_brief)
    assert await adapter.deliver_publication(object(), rec, {"title": "QA"}) == {
        "record": rec, "body": {"title": "QA"}, **expected_result,
    }


@pytest.mark.asyncio
async def test_router_keeps_voice_generation_processing_before_media_input(monkeypatch):
    from src.presentation.api.routers import agente as router

    record = {"production_id": "job", "design": adapter.DESIGN, "agente_audio": "running"}

    class Producer:
        def get(self, _production_id):
            return record

    producer = Producer()
    monkeypatch.setattr(router, "_own", lambda _production_id: record)
    monkeypatch.setattr(router, "_stage_guard", lambda *_args: None)
    monkeypatch.setattr(router, "get_producer", lambda: producer)
    monkeypatch.setattr(router.flow, "adapter", lambda _rec: adapter)
    monkeypatch.setattr(router.flow, "brief", lambda _rec, stage: {"etapa": stage})

    async def deliver_script(*_args):
        return {"voz": "en proceso"}

    async def run_stage(coroutine):
        return await coroutine

    monkeypatch.setattr(router.flow, "deliver_script", deliver_script)
    monkeypatch.setattr(router, "_run_stage", run_stage)
    result = await router.guion("job", {"segmentos": []})
    assert result["estado"] == "processing"
    assert result["siguiente"] == "consultar_trabajo"
    assert result["etapa"] == "medios"


@pytest.mark.asyncio
async def test_router_queues_media_processing_after_voice_is_ready(monkeypatch):
    from src.presentation.api.routers import agente as router

    record = {"production_id": "job", "design": adapter.DESIGN, "agente_audio": "ready",
              "agente_stage": "medios", "agente_wait": "input"}

    class Producer:
        def get(self, _production_id):
            return record

    producer = Producer()
    monkeypatch.setattr(router, "_own", lambda _production_id: record)
    monkeypatch.setattr(router, "get_producer", lambda: producer)
    monkeypatch.setattr(router.flow, "adapter", lambda _rec: adapter)

    async def passthrough(_producer, current):
        return current

    async def start_media(_producer, current, images, clips):
        assert current is record
        assert images == [{"id": "map"}]
        assert clips == []
        return {"etapa": "medios", "estado": "processing", "siguiente": "consultar_trabajo"}

    async def run_stage(coroutine):
        return await coroutine

    monkeypatch.setattr(router.flow, "recover_audio", passthrough)
    monkeypatch.setattr(router.flow, "recover_media", passthrough)
    monkeypatch.setattr(router.flow, "recover_post", passthrough)
    monkeypatch.setattr(router.flow, "start_media", start_media)
    monkeypatch.setattr(router, "_run_stage", run_stage)
    result = await router.medios("job", {"imagenes": [{"id": "map"}], "clips": []})
    assert result["estado"] == "processing"
    assert result["siguiente"] == "consultar_trabajo"


def _episode(tmp_path, *, text="El territorio cambió hoy", spoken=None):
    assets = tmp_path / "assets"
    assets.mkdir(parents=True)
    spoken = spoken or text.split()
    (assets / "script.json").write_text(json.dumps({
        "segments": [{"id": "s01", "text": text}],
        "escena": {},
    }), encoding="utf-8")
    rows = []
    for index, word in enumerate(spoken):
        rows.append({"word": word, "start": index + 1.0, "end": index + 1.4})
    (assets / "lyrics.json").write_text(json.dumps({
        "metadata": {"duration": float(len(rows) + 4)},
        "segments": [{"words": rows}],
    }), encoding="utf-8")
    return tmp_path


def _scene_plan(anchor="territorio"):
    return {
        "lugares": {"Lugar": [-65.2, -19.5]},
        "segmentos": [{"id": "s01", "plan": {
            "camara": {"center": [-65.2, -19.5], "zoom": 5, "offset": 0.1},
            "texto": {"titular": "CAMBIO VERIFICADO"},
            "componentes": [{"tipo": "army.advance", "ancla": anchor, "duracion_s": 1.5,
                             "parametros": {"at": [-65.2, -19.5]}}],
            "medios": [],
        }}],
    }


def _scene_catalog():
    return {"piezas": [{"tipo": "army.advance", "campos": {"at": {"tipo": "array"}}}]}


def test_scene_plan_anchors_against_aligned_transcript_and_accepts_camera_offset(tmp_path):
    root = _episode(tmp_path)
    plan, updated = scenes._validate_scene_plan(root, {"estilo": "v4-atlas"}, _scene_plan(),
                                                 json.loads((root / "assets/script.json").read_text()),
                                                 _scene_catalog())
    assert plan["segmentos"][0]["plan"]["camara"]["offset"] == 0.1
    assert plan["segmentos"][0]["plan"]["componentes"][0]["ancla"] == "territorio"
    assert updated["escena"]["estilo"] == "v4-atlas"


def test_scene_plan_rejects_word_present_only_in_script_not_voice(tmp_path):
    root = _episode(tmp_path, text="La frontera cambió hoy", spoken=["La", "territorio", "cambió", "hoy"])
    with pytest.raises(StageError) as raised:
        scenes._validate_scene_plan(root, {"estilo": "v4-atlas"}, _scene_plan("frontera"),
                                     json.loads((root / "assets/script.json").read_text()),
                                     _scene_catalog())
    assert any("transcript" in field["problema"] for field in raised.value.fields)


def test_anchor_requires_the_actual_word_even_when_transcript_contains_numbers():
    segment = {"start": 0.0, "end": 3.0, "words": [
        {"word": "2025", "start": 1.0}, {"word": "frontera", "start": 2.0},
    ]}
    assert scenes._validate_anchor("2025", segment, "anchor") == "2025"
    assert scenes._anchor_seconds("2025", segment) == 1.0
    for missing in ("economía", "2026", "2025#2"):
        with pytest.raises(StageError):
            scenes._validate_anchor(missing, segment, "anchor")
        with pytest.raises(StageError):
            scenes._anchor_seconds(missing, segment)


def test_scene_plan_rejects_unavailable_media_ids(tmp_path):
    root = _episode(tmp_path)
    media_piece = {"tipo": "document.clip", "campos": {
        "medio_id": {"tipo": "media-id", "requerido": True},
    }}
    with pytest.raises(StageError) as raised:
        catalog.validate_params(media_piece, {"medio_id": "not-delivered"}, "pieza.parametros", {})
    assert any("available image ID" in field["problema"] for field in raised.value.fields)


def test_scene_plan_rejects_camera_outside_allowed_range():
    with pytest.raises(StageError) as raised:
        scenes._validate_camera({"offset": 61}, "camera")
    assert any("offset" in field["problema"] for field in raised.value.fields)


def test_component_catalog_rejects_unsafe_or_unknown_parameters():
    piece = {"tipo": "army.advance", "campos": {
        "at": {"tipo": "array", "requerido": True},
        "speed": {"tipo": "number", "min": 0, "max": 2},
    }}
    assert catalog.validate_params(piece, {"at": [0, 0], "speed": 1}, "piece") == {"at": [0, 0], "speed": 1}
    for params in ({"at": [0, 0], "speed": True}, {"at": [0, 0], "speed": 3},
                   {"at": [0, 0], "extra": "x"}):
        with pytest.raises(StageError):
            catalog.validate_params(piece, params, "piece")


def test_catalog_uses_only_canonical_native_component_identities():
    def entry(ident, name, *, native_name=None, kind="component"):
        return SimpleNamespace(
            id=ident, name=name, kind=kind,
            data={"native_name": native_name} if native_name else {},
            params={"at": {"default": None}}, example={"at": [1, 2]},
            summary=f"Pieza {name}", tags=[],
        )

    canonical = entry("army.advance", "army.advance", native_name="army.advance")
    alias = entry("army.advance-legacy", "army.advance", native_name="army.advance")
    unregistered = entry("image.unverified", "image.unverified")

    class Service:
        def styles(self, design):
            assert design == adapter.DESIGN
            return {"styles": [{"id": "v4-atlas"}]}

        def style(self, design, style_id, orientation):
            return {"revision": "r1"}

        def catalog(self, design, style_id, orientation):
            return {
                "design_id": design, "estilo": style_id, "estilo_revision": "r1",
                "entries": [canonical, alias, unregistered, entry("folder", "folder", kind="set")],
            }

    selected = catalog.catalog_for_style(Service(), "v4-atlas")
    assert [piece["tipo"] for piece in selected["piezas"]] == ["army.advance"]
    assert set(selected["piezas"][0]) == {"tipo", "para_que", "familia", "campos"}
    with pytest.raises(StageError):
        catalog.catalog_detail(Service(), style_id="v4-atlas", component_type="army.advance-legacy")


def test_real_showcase_catalog_matches_the_native_registry_for_each_style_and_format():
    service = adapter._service()
    engine_catalog = json.loads((settings.templates_dir /
        "nodeatlas/atlas-en-movimiento/engine/tactico/components.json").read_text(encoding="utf-8"))
    native = {row["name"] for row in engine_catalog["components"]}
    assert len(native) == 118

    for row in service.styles(adapter.DESIGN)["styles"]:
        style = row["id"]
        unavailable = set(service.style(adapter.DESIGN, style, "9x16").get("unavailable_components", []))
        expected = native - unavailable
        by_orientation = []
        for orientation in catalog.FORMATS:
            result = catalog.catalog_for_style(service, style_id=style, orientation=orientation)
            types = {piece["tipo"] for piece in result["piezas"]}
            assert types == expected
            by_orientation.append(types)
        assert by_orientation[0] == by_orientation[1]


def test_catalog_index_paginates_and_detail_returns_only_the_requested_schema():
    service = adapter._service()
    first = catalog.catalog_index(service, style_id="v4-atlas", limit=12)
    second = catalog.catalog_index(service, style_id="v4-atlas", offset=12, limit=12)
    assert first["total"] == 118
    assert len(first["piezas"]) == 12 and first["siguiente_offset"] == 12
    assert len(second["piezas"]) == 12 and second["siguiente_offset"] == 24
    assert not any("campos" in piece for piece in first["piezas"])
    assert {piece["tipo"] for piece in first["piezas"]}.isdisjoint(
        {piece["tipo"] for piece in second["piezas"]}
    )

    search = catalog.catalog_index(service, style_id="v4-atlas", query="helicóptero", limit=5)
    assert [piece["tipo"] for piece in search["piezas"]] == ["air.helicopter"]
    detail = catalog.catalog_detail(service, style_id="v4-atlas", component_type="air.helicopter")
    assert detail["pieza"]["tipo"] == "air.helicopter"
    assert "campos" in detail["pieza"]


def test_catalog_functions_accept_english_and_legacy_python_keywords():
    entry = SimpleNamespace(
        id="army.advance", name="army.advance", kind="component",
        data={"native_name": "army.advance"}, params={}, summary="Avance de fuerzas", tags=[],
    )

    class Service:
        def styles(self, design):
            return {"styles": [{"id": "v4-atlas"}]}

        def style(self, design, style_id, orientation):
            return {"revision": "r1"}

        def catalog(self, design, style_id, orientation):
            return {
                "design_id": design, "estilo": style_id, "estilo_revision": "r1", "entries": [entry],
            }

    service = Service()
    current = catalog.catalog_for_style(service, style_id="v4-atlas", orientation="16x9")
    legacy = catalog.catalog_for_style(service, estilo="v4-atlas", formato="16x9")
    assert legacy == current
    assert set(current) == {"diseno", "estilo", "estilo_revision", "formato", "piezas"}

    current_index = catalog.catalog_index(service, style_id="v4-atlas", orientation="16x9", family="army")
    legacy_index = catalog.catalog_index(service, estilo="v4-atlas", formato="16x9", familia="army")
    assert legacy_index == current_index

    current_detail = catalog.catalog_detail(
        service, style_id="v4-atlas", component_type="army.advance", orientation="16x9")
    legacy_detail = catalog.catalog_detail(service, estilo="v4-atlas", tipo="army.advance", formato="16x9")
    assert legacy_detail == current_detail
    assert set(current_detail) == {"diseno", "estilo", "estilo_revision", "formato", "pieza"}


def test_catalog_media_and_place_parameters_resolve_only_from_delivered_inputs():
    piece = catalog.catalog_detail(adapter._service(), style_id="v4-atlas", component_type="image.hex")["pieza"]
    assert piece["campos"]["medio_id"]["tipo"] == "media-id"
    assert piece["campos"]["medio_id"]["requerido"] is True
    available = {"foto-1": "assets/media/P01.png"}
    places = {"La Paz": [-68.1193, -16.4897]}
    clean = catalog.validate_params(
        piece,
        {"medio_id": "foto-1", "at": "La Paz", "credit": "Crédito publicado"},
        "pieza.parametros", available, places,
    )
    assert clean == {"src": "assets/media/P01.png", "at": "La Paz", "credit": "Crédito publicado"}

    with pytest.raises(StageError):
        catalog.validate_params(piece, {"medio_id": "ruta/externa.png", "at": "La Paz"},
                                "pieza.parametros", available, places)
    with pytest.raises(StageError):
        catalog.validate_params(piece, {"medio_id": "foto-1", "at": "Narnia"},
                                "pieza.parametros", available, places)
    with pytest.raises(StageError):
        catalog.validate_params(piece, {"at": "La Paz"}, "pieza.parametros", available, places)


def test_catalog_index_rejects_unbounded_or_malformed_queries():
    service = adapter._service()
    for kwargs in ({"offset": -1}, {"limit": catalog.MAX_PAGE_SIZE + 1},
                   {"limit": True}, {"query": "x" * 101}, {"family": "../assets"},
                   {"familia": "../assets"}):
        with pytest.raises(StageError):
            catalog.catalog_index(service, style_id="v4-atlas", **kwargs)
