"""Adaptadores del modo asistente: instrucciones sin fugas, plan del noticiero reproduce el demo y rechazos por campo."""
from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path

import pytest

from src.config.settings import settings
from src.core.agente import catalog, designs, flow
from src.core.agente.designs import docs, noticiero

DEMO = settings.templates_dir / "nodeatlas/resumen-geopolitico-demo"
LEAK = re.compile(r"(\.py\b|python|src/|/home/|work/|assets/|build_scene|escena_lib|check\.py|\bssh\b|Codex|Terra|Haiku|\.mjs|"
                  r"\.js\b|sandbox|nodehistory|_atlas|lyrics\.json|scene\.json|script\.json|\$N|\$EP)", re.I)
REC = {"design": noticiero.DESIGN, "estilo": "original", "topic": "Resumen de la semana", "description": "",
       "category_path": "node_atlas", "target_minutes": 3}

needs_demo = pytest.mark.skipif(not DEMO.is_dir(), reason="falta el episodio demo del noticiero")


def test_registry_lists_adapters_by_enabled_json():
    assert designs.optional("cara-a-cara").NAME == "cara-a-cara"
    assert designs.optional(noticiero.DESIGN).NAME == "noticiero"
    assert designs.optional("rough").NAME == "rough"
    assert catalog.design(noticiero.DESIGN)["adaptador"] == "noticiero"


@pytest.mark.parametrize("stage", ["investigacion", "guion", "medios", "escenas"])
def test_noticiero_instructions_do_not_leak_internals(stage):
    text = json.dumps(noticiero.brief(REC, stage), ensure_ascii=False)
    assert not LEAK.findall(text), LEAK.findall(text)


def test_noticiero_instructions_come_from_kit_documents():
    for stage in ("investigacion", "guion", "medios", "escenas"):
        guidance = noticiero._docs(stage)
        assert guidance and not guidance.startswith("[English guidance requires an update")
    assert "Newsreader voice and structure" in noticiero.brief(REC, "guion")["instrucciones"]


def test_docs_reader_drops_code_blocks_and_commands(tmp_path):
    doc = tmp_path / "x.md"
    doc.write_text("# T\n\n## 1. Uno\nTexto util. Ejecuta `python3 tools/x.py` ahora.\n\n```bash\nrm -rf /\n```\n\n- punto bueno\n- usa check.py\n")
    out = docs.read(doc, ["1."])
    assert "Texto util." in out and "punto bueno" in out
    assert "python3" not in out and "rm -rf" not in out and "check.py" not in out


def _episode(tmp_path: Path):
    ep = tmp_path / "ep"
    (ep / "assets").mkdir(parents=True)
    for name in ("script.json", "lyrics.json", "song.qc.json", "song-outro.mp3", "song.mp3"):
        shutil.copy(DEMO / "assets" / name, ep / "assets" / name)
    shutil.copytree(DEMO / "assets/media", ep / "assets/media")
    for f in (ep / "assets/media").glob("*"):
        if f.suffix != ".jpg" and f.name != "CREDITS.md":
            f.unlink()
    (ep / "index.html").write_text("<!doctype html>")
    (ep / "assets/config.json").write_text(json.dumps({"configs": [{"estilo": "original", "sceneUrl": "assets/scene.json",
                                                                    "audio": {"src": "assets/song-outro.mp3"},
                                                                    "lyricsUrl": "assets/lyrics.json"}]}))
    return ep


def _plan_from_demo(ep: Path) -> dict:
    scene = json.loads((DEMO / "assets/scene.json").read_text())
    timer = noticiero._check_module().make_timer(noticiero._lyric_words(ep))
    ranges, fin = noticiero._segment_ranges(ep), noticiero._voice_end(ep)
    segs = [{"id": sid, "camara": [], "piezas": []} for sid, *_ in ranges]

    def home(t):
        return next((i for i, (_s, a, b) in enumerate(ranges) if a - 1.0 <= t <= b + 0.3), None)

    def put(item, key):
        t = timer(item.get("t"))
        i = None if t is None or t >= fin else home(t)
        if i is None or item.get("region") in {"SaharaOcupado", "SaharaLibre"}:
            return
        row = {("tipo" if k == "type" else k): v for k, v in item.items()} if key == "piezas" else dict(item)
        # The reference scene's anchors are resolved against the whole voice.
        # Pin each entry to its original absolute time before assigning it to a
        # script segment; plan anchors in the assistant contract are local.
        row["t"] = t
        if isinstance(row.get("src"), str):
            row["src"] = row["src"][6:-4]
        segs[i][key].append(row)

    for k in scene["camera"]:
        put(k, "camara")
    for k in scene["hud"] + scene["layers"]:
        put(k, "piezas")
    eu = re.search(r'EU = "([^"]+)"', (DEMO / "work/build_scene.py").read_text()).group(1).split()
    regions = {"UE27": eu, "EstadosRojos": ["US-TX", "US-PA", "US-OH", "US-NC", "US-ME", "US-GA", "US-IA"],
               "UAOcupada": ["UA-43", "UA-40", "UA-14", "UA-09", "UA-65", "UA-23"]}
    return {"lugares": scene["places"], "regiones": regions, "cierre": {"tipo": 1}, "segmentos": segs}


@needs_demo
def test_plan_rebuilds_the_demo_scene_and_passes_the_kit_validators(tmp_path):
    ep = _episode(tmp_path)
    plan = _plan_from_demo(ep)
    prepared, _warnings, summary = noticiero.assemble(ep, REC, plan)
    scene = prepared["scene"]
    assert len(scene["hud"]) == 86 and len([x for x in scene["layers"] if x["type"] == "arc"]) == 11
    assert summary["segmentos"] == 14 and summary["palabras"] == 470


@needs_demo
@pytest.mark.parametrize("mutate,field,text", [
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "hologram", "t": "@democratas"}), ".tipo", "unknown piece"),
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "topic", "text": "x", "t": "@democratas", "glitter": 1}), ".glitter", "not allowed"),
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "note", "text": "x", "t": "@ormuz"}), ".t", "segment"),
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "note", "text": "x", "t": "@zzzzzz"}), ".t", "not a spoken word"),
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "photo-frame", "src": "no-existe", "t": "@democratas"}), ".src", "was not submitted"),
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "city", "at": "Narnia", "text": "N", "t": "@democratas"}), ".at", "not declared"),
    (lambda p: p["segmentos"][1]["piezas"].append({"tipo": "counter", "value": "mucho", "t": "@democratas"}), ".value", "number"),
    (lambda p: p["segmentos"].pop(), "segmentos", "one item per script segment"),
])
def test_invalid_plans_are_rejected_with_the_field(tmp_path, mutate, field, text):
    ep = _episode(tmp_path)
    plan = _plan_from_demo(ep)
    mutate(plan := copy.deepcopy(plan))
    with pytest.raises(flow.StageError) as raised:
        noticiero.assemble(ep, REC, plan)
    assert any(f["campo"].endswith(field) and text in f["problema"] for f in raised.value.fields), raised.value.fields
    assert not (ep / "assets/scene.json").exists()


NEWS_REC = {"design": noticiero.DESIGN, "estilo": "original", "style_revision": "rev", "topic": "Prueba", "target_minutes": 3.0}


def test_news_index_is_the_kit_entry_and_keeps_the_map_below_the_hud(tmp_path):
    from src.core.explainer import native_production as native
    root = tmp_path / "video"
    native.scaffold(dict(NEWS_REC), root)
    source = native.news_index_source()
    assert (root / "index.html").read_bytes() == source.read_bytes()
    html = source.read_text(encoding="utf-8")
    assert "#stage>canvas{" in html
    assert not re.search(r"(^|[\s,}])canvas\s*\{", html), "un canvas suelto taparia el HUD"
    assert "fonts.css" in html and "maplibre-gl.css" in html


def test_news_index_drift_is_detected_and_repaired(tmp_path):
    from src.core.explainer import native_production as native
    root = tmp_path / "video"
    native.scaffold(dict(NEWS_REC), root)
    (root / "index.html").write_text("<!doctype html><title>a mano</title>", encoding="utf-8")
    assert native.news_index_problems(root)
    native.write_news_index(root)
    assert native.news_index_problems(root) == []


def test_frames_differ_ignores_identical_frames_and_flags_a_drawn_block():
    import io
    from PIL import Image
    from src.core.agente import review
    base = Image.new("RGB", (320, 180), (10, 10, 10))
    buf = io.BytesIO()
    base.save(buf, "PNG")
    same = buf.getvalue()
    assert review.frames_differ(same, same) is False
    covered = base.copy()
    covered.paste((255, 255, 255), (40, 40, 200, 120))
    buf2 = io.BytesIO()
    covered.save(buf2, "PNG")
    assert review.frames_differ(same, buf2.getvalue()) is True


def test_sample_times_always_include_the_poster_moment():
    from src.core.agente import review
    assert review.POSTER_TIME in review.sample_times(139.9)
    assert review.sample_times(None) == [review.POSTER_TIME]


def test_miniatura_flag_is_true_for_noticiero_and_false_for_cara_a_cara():
    from src.core.agente import catalog
    assert catalog.miniatura(noticiero.DESIGN) is True
    assert catalog.miniatura("cara-a-cara") is False


def test_public_status_reports_processing_while_the_final_review_runs():
    from src.core.agente import flow
    rec = {"agente_stage": "escenas", "agente_wait": "running", "agente_audio": "ready", "agente_post": "running"}
    status = flow.public_status(rec)
    assert status["estado"] == "processing" and status["etapa"] == "revision"


@needs_demo
def test_news_dynamic_style_is_used_in_scene_and_config(tmp_path):
    ep = _episode(tmp_path)
    plan = _plan_from_demo(ep)
    prepared, _warnings, _summary = noticiero.assemble(ep, {**REC, 'estilo': 'dynamic-news'}, plan)
    assert prepared['scene']['estilo'] == 'dynamic-news'
    assert prepared['config']['configs'][0]['estilo'] == 'dynamic-news'
