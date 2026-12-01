from __future__ import annotations

import json
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.core.agente import flow
from src.core.agente.designs import atlas_cinematico as adapter
from src.core.agente.designs.docs import INTERNAL
from src.core.explainer import native_production as native

research = import_module(f"{adapter.__name__}.research")
scenes = import_module(f"{adapter.__name__}.scenes")
script_module = import_module(f"{adapter.__name__}.script")


def _record(**patch):
    rec = {
        "design": "atlas-cinematico",
        "estilo": "satelite-realista",
        "style_revision": adapter.selected_style("satelite-realista")[0]["revision"],
        "topic": "Rutas comerciales",
        "description": "",
        "target_minutes": 2,
        "narrative_id": None,
        "voice": "Orus",
        "category_path": "node_atlas",
    }
    rec.update(patch)
    return rec


def _fixture_episode(root: Path):
    (root / "assets/media").mkdir(parents=True, exist_ok=True)
    (root / "work").mkdir(parents=True, exist_ok=True)
    words = ["Texas", "conecta", "rutas", "comerciales", "del", "sur"]
    lyric_words = [{"word": word, "start": index * 0.5, "end": index * 0.5 + 0.35}
                   for index, word in enumerate(words)]
    script = {"title": "Rutas comerciales", "design": "atlas-cinematico", "target_minutes": 2,
              "voice": "Orus", "language": "es",
              "segments": [{"id": "s01", "text": "Texas conecta rutas comerciales del sur.", "tone": "cercano"}]}
    lyrics = {"metadata": {"duration": 20}, "segments": [{"words": lyric_words}]}
    research = {"sources": [{"id": "source-01", "title": "Fuente de prueba", "url": "https://example.org/source"}]}
    config = {"configs": [{"design": "atlas-cinematico", "estilo": "satelite-realista",
                            "sceneUrl": "assets/scene.json", "lyricsUrl": "assets/lyrics.json",
                            "audio": {"src": "assets/song.mp3"}}]}
    (root / "assets/script.json").write_text(json.dumps(script), encoding="utf-8")
    (root / "assets/lyrics.json").write_text(json.dumps(lyrics), encoding="utf-8")
    (root / "research.json").write_text(json.dumps(research), encoding="utf-8")
    (root / "research.md").write_text(
        "# Evidencia\n\n| fact-01 | Exportaciones de bienes comprobadas | 125.5 | millones USD | 2025 | exportaciones de bienes | https://example.org/source |\n",
        encoding="utf-8",
    )
    (root / "assets/config.json").write_text(json.dumps(config), encoding="utf-8")
    (root / "assets/song.mp3").write_bytes(b"audio")
    return script, lyrics, research, config


def _fixture_repeated_anchor_episode(root: Path):
    _fixture_episode(root)
    segments = [
        {"id": "s01", "text": "Texas abre la ruta.", "tone": "cercano"},
        {"id": "s02", "text": "Texas pasa Texas y cierra.", "tone": "cercano"},
    ]
    words = [
        ("Texas", 0.0, 0.2), ("abre", 0.3, 0.5), ("la", 0.6, 0.7), ("ruta", 0.8, 1.0),
        ("Texas", 2.0, 2.2), ("pasa", 2.3, 2.5), ("Texas", 2.6, 2.8), ("y", 2.9, 3.0),
        ("cierra", 3.1, 3.4),
    ]
    script = {"title": "Rutas comerciales", "design": "atlas-cinematico", "target_minutes": 2,
              "voice": "Orus", "language": "es", "segments": segments}
    lyrics = {"metadata": {"duration": 12},
              "segments": [{"words": [{"word": word, "start": start, "end": end}
                            for word, start, end in words]}]}
    (root / "assets/script.json").write_text(json.dumps(script), encoding="utf-8")
    (root / "assets/lyrics.json").write_text(json.dumps(lyrics), encoding="utf-8")
    return script, lyrics


def test_atlas_schema_is_not_misclassified_as_news(monkeypatch, tmp_path):
    monkeypatch.setattr("src.core.agente.catalog.design", lambda _design: pytest.fail("native schema consulted MCP catalog"))
    assert native.is_news("sandbox-a476d9552a6cf43f01c78eb8")
    assert native.is_atlas_cinematic("atlas-cinematico")
    assert not native.is_news("atlas-cinematico")
    style, listing = native.selected_style("atlas-cinematico", "satelite-realista")
    assert style["revision"] == next(row["revision"] for row in listing["styles"] if row["id"] == "satelite-realista")
    root = tmp_path / "native-scaffold"
    native.scaffold(_record(), root)
    assert _read_json(root / "assets/script.json")["voice"] == "Orus"


def test_unknown_native_schemas_use_local_contract_then_legacy_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr("src.core.agente.catalog.design", lambda _design: pytest.fail("native schema consulted MCP catalog"))
    monkeypatch.setattr(native, "settings", SimpleNamespace(templates_dir=tmp_path))
    definitions = tmp_path / "_tools/design-definitions"

    def add_design(ident, **fields):
        path = definitions / ident / "design.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"id": ident, **fields}), encoding="utf-8")

    add_design("future-cinema", engine_id="nodehistory/_atlas", native_scene_schema="atlas-v1")
    add_design("old-news", engine_id="nodehistory/_atlas", production_template={"demo": True, "folder": "nodeatlas/old-news"})
    demo = tmp_path / "nodeatlas/old-news"
    demo.mkdir(parents=True)
    (demo / "manifest.json").write_text("{}", encoding="utf-8")
    add_design("moving-atlas", engine_id="nodehistory/_atlas")
    add_design("unrelated", engine_id="nodehistory/other")
    assert native.is_atlas_cinematic("future-cinema")
    assert not native.is_news("future-cinema")
    assert native.is_news("old-news")
    assert native.scene_schema("moving-atlas") is None
    assert native.scene_schema("unrelated") is None


def test_styles_and_voices_follow_canonical_atlas_profiles():
    listing = adapter.styles()
    assert listing["default"] == "satelite-realista"
    assert {row["id"] for row in listing["styles"]} == {
        "historico-papel", "politico", "satelite-noticiero", "oscuro", "claro", "espacio",
        "satelite-etiquetado", "satelite-realista",
    }
    assert {row["id"] for row in adapter.voices()["voices"]} == {"Orus", "Sulafat"}
    assert adapter.voices()["default"] == "Orus"


def test_scene_brief_exposes_a_plan_without_private_paths():
    brief = adapter.brief(_record(), "escenas")
    serialized = json.dumps(brief, ensure_ascii=False)
    assert "segmentos" in brief["limites"]["plan"]
    assert "camara" in serialized and "atlas.persistentPortrait" in serialized
    for forbidden in ("assets/", "scene.json", "lyrics.json", "script.json", "src/", "_atlas", "nodehistory"):
        assert forbidden not in serialized
    assert not INTERNAL.search(serialized)


def test_server_compiles_plan_and_official_checker_accepts_native_scene(tmp_path):
    root = tmp_path / "episode"
    script, _lyrics, _research, _config = _fixture_episode(root)
    canonical, facts = research._validated_research(root)
    (root / "research.json").write_text(json.dumps(canonical), encoding="utf-8")
    assert facts[0]["value"] == 125.5 and facts[0]["unit"] == "millones USD"
    plan = {
        "lugares": {"Austin": [-97.7431, 30.2672]},
        "regiones": {"Texas": ["US-TX"]},
        "segmentos": [{
            "id": "s01",
            "camara": [{"componente": "atlas.cameraFly", "ancla": "@Texas",
                        "parametros": {"focus": "Austin", "span": 30}}],
            "piezas": [{"componente": "atlas.highlight", "ancla": "@Texas",
                        "parametros": {"region": "US-TX", "style": "olive"}}],
        }],
        "datos": [{"id": "exportaciones-2025", "fact_id": "fact-01"}],
    }
    scene = scenes._compile_plan(root, _record(), plan)
    prepared = native.prepare_atlas_cinematic_scene(_record(), scene, _read_json(root / "assets/config.json"))
    (root / "assets/scene.json").write_text(json.dumps(prepared["scene"]), encoding="utf-8")
    (root / "assets/config.json").write_text(json.dumps(prepared["config"]), encoding="utf-8")
    assert scene["format"] == "atlas-v1"
    assert scene["look"] == "satelite-realista"
    assert scene["layers"][0]["type"] == "highlight"
    assert scene["camera"][0]["focus"] == "Austin"
    assert scene["data"]["exportaciones-2025"] == {
        "fact_id": "fact-01", "value": 125.5, "unit": "millones USD", "label": "exportaciones de bienes",
        "year": "2025", "scope": "exportaciones de bienes", "source": "source-01", "illustrative": False,
    }
    bad_plan = json.loads(json.dumps(plan))
    bad_plan["datos"][0]["value"] = 1
    with pytest.raises(flow.StageError) as error:
        scenes._compile_plan(root, _record(), bad_plan)
    assert error.value.fields[0]["campo"] == "datos[0]"
    bad_animation = json.loads(json.dumps(plan))
    bad_animation["animaciones"] = [{"segmento": "s01", "pieza": 0, "entrada": "fade"}]
    with pytest.raises(flow.StageError) as error:
        scenes._compile_plan(root, _record(), bad_animation)
    assert error.value.fields[0]["campo"] == "animaciones[0].entrada"
    checked = scenes._run_check(root, ready=True)
    assert checked["ok"] is True
    assert checked["layers"] == 1


def test_anchor_occurrences_are_segment_local_and_resolve_to_numeric_times(tmp_path):
    root = tmp_path / "episode"
    script, _lyrics = _fixture_repeated_anchor_episode(root)
    script_segments = script["segments"]

    assert scenes._validate_voice_anchor(root, script_segments, 1, "@Texas", "local") == 2.0
    assert scenes._validate_voice_anchor(root, script_segments, 1, "@Texas#2:end", "local-second") == 2.8
    assert scenes._validate_voice_anchor(root, script_segments, None, "@Texas#2", "global-second") == 2.0
    assert scenes._validate_voice_anchor(root, script_segments, None, "@Texas#3", "global-third") == 2.6

    plan = {
        "lugares": {"Austin": [-97.7431, 30.2672]}, "regiones": {},
        "segmentos": [
            {"id": "s01", "camara": [{"componente": "atlas.cameraFly", "ancla": "@Texas",
                                         "parametros": {"focus": "Austin", "span": 30}}],
             "piezas": [{"componente": "atlas.title", "ancla": "@Texas", "hasta": "@Texas:end",
                         "parametros": {"text": "Inicio"}}]},
            {"id": "s02", "camara": [{"componente": "atlas.cameraFly", "ancla": "@Texas#2",
                                         "parametros": {"focus": "Austin", "span": 30}}],
             "piezas": [{"componente": "atlas.title", "ancla": "@Texas", "hasta": "@Texas#2:end",
                         "parametros": {"text": "Repetición local"}}]},
        ],
        "cambios_look": [{"ancla": "@Texas#2", "look": scenes._look_ids()[0]}],
    }
    scene = scenes._compile_plan(root, _record(), plan)
    assert scene["camera"][1]["t"] == 2.6
    assert scene["layers"][1]["t"] == 2.0
    assert scene["layers"][1]["out"] == 2.8
    assert scene["looks"][0]["t"] == 2.0


def test_numeric_visual_claims_require_matching_verified_data_but_qualitative_layers_work(tmp_path):
    root = tmp_path / "episode"
    _fixture_episode(root)
    canonical, _facts = research._validated_research(root)
    (root / "research.json").write_text(json.dumps(canonical), encoding="utf-8")
    plan = {
        "lugares": {"Austin": [-97.7431, 30.2672]}, "regiones": {},
        "segmentos": [{
            "id": "s01",
            "camara": [{"componente": "atlas.cameraFly", "ancla": "@Texas",
                        "parametros": {"focus": "Austin", "span": 30}}],
            "piezas": [{"componente": "atlas.metric", "ancla": "@Texas", "parametros": {
                "label": "Exportaciones", "value": 125.5, "unit": "millones USD",
                "dataRef": "exportaciones-2025",
            }}],
        }],
        "datos": [{"id": "exportaciones-2025", "fact_id": "fact-01"}],
    }
    scene = scenes._compile_plan(root, _record(), plan)
    assert scene["layers"][0]["value"] == 125.5
    assert scene["layers"][0]["dataRef"] == "exportaciones-2025"
    assert scene["data"]["exportaciones-2025"]["source"] == "source-01"

    missing_ref = json.loads(json.dumps(plan))
    missing_ref["segmentos"][0]["piezas"][0]["parametros"].pop("dataRef")
    with pytest.raises(flow.StageError) as error:
        scenes._compile_plan(root, _record(), missing_ref)
    assert error.value.fields[0]["campo"].endswith(".dataRef")

    mismatched_value = json.loads(json.dumps(plan))
    mismatched_value["segmentos"][0]["piezas"][0]["parametros"]["value"] = 1
    with pytest.raises(flow.StageError) as error:
        scenes._compile_plan(root, _record(), mismatched_value)
    assert error.value.fields[0]["campo"].endswith(".value")

    mismatched_unit = json.loads(json.dumps(plan))
    mismatched_unit["segmentos"][0]["piezas"][0]["parametros"]["unit"] = "%"
    with pytest.raises(flow.StageError) as error:
        scenes._compile_plan(root, _record(), mismatched_unit)
    assert error.value.fields[0]["campo"].endswith(".unit")

    qualitative = json.loads(json.dumps(plan))
    qualitative["segmentos"][0]["piezas"] = [{"componente": "atlas.highlight", "ancla": "@Texas",
                                               "parametros": {"region": "US-TX", "style": "olive"}}]
    qualitative.pop("datos")
    qualitative_scene = scenes._compile_plan(root, _record(), qualitative)
    assert qualitative_scene["layers"][0]["type"] == "highlight"


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_research_requires_source_linked_fact_rows(tmp_path):
    sources = [{"title": "Source", "url": f"https://example.org/{index}", "fecha": "2025-01-01"}
               for index in range(1, 4)]
    rows = [f"| fact-{index:02d} | Hecho verificable {index} | {index * 10}.5 | USD | 2025 | comercio de bienes | {sources[index % 3]['url']} |"
            for index in range(1, 9)]
    markdown = "# Evidencia\n\n" + "\n".join(rows)
    assert adapter.validate_research(_record(target_minutes=2), markdown, sources) == []
    assert adapter.validate_research(_record(target_minutes=2), "# Evidencia\n\n" + "\n".join(rows[:7]), sources)
    malformed_rows = [row.replace(f"| {index * 10}.5 |", "| 1,000 |") for index, row in enumerate(rows, start=1)]
    assert adapter.validate_research(_record(target_minutes=2), "# Evidencia\n\n" + "\n".join(malformed_rows), sources)
    evidence_root = tmp_path / "evidence"
    evidence_root.mkdir()
    (evidence_root / "research.json").write_text(json.dumps({"sources": sources}), encoding="utf-8")
    markdown = "# Evidencia\n\n" + rows[0].replace("| 10.5 |", "| — |") + "\n" + "\n".join(rows[1:])
    (evidence_root / "research.md").write_text(markdown, encoding="utf-8")
    canonical, facts = research._validated_research(evidence_root)
    assert canonical["facts"][0] == {
        "id": "fact-01", "claim": "Hecho verificable 1", "value": None, "unit": "USD", "year": "2025",
        "scope": "comercio de bienes", "sourceIds": ["source-02"],
    }
    assert facts[1]["value"] == 20.5 and facts[1]["unit"] == "USD"


@pytest.mark.asyncio
async def test_audio_uses_selected_voice_and_keeps_it_in_the_record(tmp_path, monkeypatch):
    root_parent = tmp_path / "videos"
    root = root_parent / "voice-check"
    _fixture_episode(root)
    log = tmp_path / "audio.log"
    log.touch()
    rec = {"production_id": "p1", "video_id": "voice-check", "voice": "Sulafat", "design": "atlas-cinematico",
           "target_minutes": 2, "log_path": str(log)}

    class Producer:
        def get(self, _production_id):
            return rec

        async def _update(self, _production_id, **patch):
            rec.update(patch)

        def _root(self, _record):
            return root_parent

    producer = Producer()
    calls = []

    async def fake_command(argv, _log, _timeout):
        args = list(map(str, argv))
        calls.append(args)
        if "narrate.py" in args[1]:
            (root / "assets/song.mp3").write_bytes(b"voice")
            (root / "assets/song.qc.json").write_text(json.dumps({"voice": "Sulafat", "wer_aprox": 0.03}), encoding="utf-8")
        else:
            (root / "assets/lyrics.json").write_text(json.dumps({"metadata": {"duration": 12}, "segments": [{"words": []}]}), encoding="utf-8")

    monkeypatch.setattr("src.core.explainer.native_production.command", fake_command)
    monkeypatch.setattr("src.core.explainer.producer._script_hash", lambda _root: "audio-v1:test")
    monkeypatch.setattr("src.core.explainer.producer._write_phase", lambda *_args: None)
    monkeypatch.setattr("src.core.explainer.producer.host_timeout_seconds", lambda _minutes: 10)
    monkeypatch.setattr(script_module, "_kit_dir", lambda: tmp_path / "kit")
    await adapter.audio(producer, "p1")
    voice_call = calls[0]
    assert voice_call[voice_call.index("--voice") + 1] == "Sulafat"
    assert voice_call[voice_call.index("--model") + 1] == "gemini-3.8-flash-tts"
    voice_profile = _read_json(root / "work/voice.json")
    assert voice_profile["voice"]["voice"] == "Sulafat"
    assert "choices" not in voice_profile["voice"]
    assert rec["agente_audio"] == "ready"


def test_unknown_component_types_fail_closed():
    component = {'params': {'mystery': {'type': 'unsupported_future_type'}}}
    with pytest.raises(flow.StageError):
        scenes._validate_component_parameters(component, {'mystery': {'unexpected': 'value'}}, 'piezas[0]')
