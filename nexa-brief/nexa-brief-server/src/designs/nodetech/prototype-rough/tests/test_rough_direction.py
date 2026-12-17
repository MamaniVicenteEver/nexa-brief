import asyncio
import importlib.util
from types import SimpleNamespace

import pytest

from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.designs import for_design, rough, rough_catalog


def example():
    return dict(angles=[dict(angle="Crea una tienda", audience="Dueños de comercio", curiosity=5, usefulness=5, demonstration=5),
                        dict(angle="Historia de los modelos", audience="Público de historia", curiosity=2, usefulness=2, demonstration=2)],
                chosen=1, why="Una tarea que se puede repetir", promise="¿Quién detecta el error?",
                example="Un pago duplicado", investigate=["¿Cómo se detecta?"], omit=["Historia de la IA"], cover="Un recibo doble")


def test_direction_gate_and_resume():
    record = dict(design="rough", topic="Pagar dos veces", production_id="demo", agente_stage="direccion",
                  agente_wait="input", target_minutes=4)
    async def update(key, **patch):
        record.update(patch)
    producer = SimpleNamespace(get=lambda key: dict(record), _update=update)
    assert flow.public_status(record)["siguiente"] == "entregar_direccion"
    assert flow.brief(record)["limites"]["budget"]["max_topics"] == 2
    assert rough._targets(record)["minutes"] == 4
    assert for_design("rough").plan_request(4) == (4, False, [])
    with pytest.raises(flow.StageError):
        asyncio.run(flow.deliver_research(producer, record, "omitir dirección", []))
    for bad in [{"chosen":2}, {"investigate":["Punto uno", "Punto dos", "Punto tres"]}, {"chosen":True}]:
        with pytest.raises(flow.StageError):
            asyncio.run(flow.deliver_direction(producer, record, {**example(), **bad}))
        assert record["agente_stage"] == "direccion"
    asyncio.run(flow.deliver_direction(producer, record, example()))
    assert record["agente_stage"] == "investigacion"
    for stage in ("investigacion", "guion", "medios", "escenas"):
        assert flow.brief(record, stage)["limites"]["direction"]["angle"] == "Crea una tienda"
    with pytest.raises(flow.StageError):
        asyncio.run(flow.deliver_direction(producer, record, example()))


def test_dialogue_has_a_spoken_bridge_and_two_choices(tmp_path):
    check = for_design("rough").check_dialogue
    q = "¿Lo envías o lo revisas?"
    row = dict(id="cierre", on_screen_question=q)
    for bridge in ("", "Ahora te pregunto a ti, en serio. "):
        with pytest.raises(flow.StageError):
            check([{**row, "text":bridge+q}])
    check([{**row, "text":"Tienes el pedido listo para salir. "+q}])
    scene = {"planos":[{"tipo":"rough.introv1","segundo":0,"parametros":{"text":"Prueba"}}]}
    with pytest.raises(flow.StageError):
        rough.assemble(tmp_path, {"rough_direction":example(), "topic":"Prueba"}, scene)
    scene["planos"].extend([
        {"tipo":"rough.decision","ancla":"Tienes el pedido","hasta":"Gracias por",
         "parametros":{"first":"Enviar", "second":"Revisar", "subject":"El pedido"}},
        {"tipo":"common.question","ancla":"Lo envías","hasta":"Gracias por","parametros":{"text":q}}])
    beats = rough.assemble(tmp_path, {"rough_direction":example(), "topic":"Prueba"}, scene)["beats"]
    assert [b["layer"] for b in beats[-2:]] == ["main", "overlay"]
    for key, entry in rough_catalog.components().items():
        if not (entry.get("data") or {}).get("max_chars"):
            continue
        rough_catalog.validate_params(tmp_path, key, entry["example"])
        with pytest.raises(flow.StageError):
            rough_catalog.validate_params(tmp_path, key, {**entry["example"], next(iter(entry["params"])): "x"*90})


def test_voice_groups_use_one_speaker_without_tone_resets(monkeypatch, tmp_path):
    path = settings.templates_dir / "_tools/explainer-kit/tools/narrate.py"
    spec = importlib.util.spec_from_file_location("rough_narration_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    clips = [{"id":str(i),"text":f"Frase {i}.","continuous":True,"style":"Perfil estable","act":i//3} for i in range(6)]
    groups = mod.continuous_groups(clips,2)
    assert groups == [clips[:3],clips[3:]]
    calls = []
    monkeypatch.setattr(mod.tts,"with_key_rotation",lambda model,fn:fn("test"))
    monkeypatch.setattr(mod.tts,"gemini_annotated",lambda chunks,f,**kw:calls.append((chunks,kw)))
    for group in groups:
        mod._generate_group({},group,tmp_path/"demo.wav","Sadaltager","3.8")
    assert len(calls)==2 and all(len(chunks)==1 and kw["voice"]=="Sadaltager" for chunks,kw in calls)
    assert calls[0][0][0]["text"] == "Frase 0.\nFrase 1.\nFrase 2."


def test_cached_alignment_is_bound_to_final_audio(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(settings.templates_dir / "_tools/explainer-kit/tools"))
    import rough_alignment
    (tmp_path/"assets").mkdir()
    (tmp_path/"work").mkdir()
    mp3 = tmp_path/"work/narration.mp3"
    song = tmp_path/"assets/song.mp3"
    mp3.write_bytes(b"audio")
    word = SimpleNamespace(word="Ejemplo", start=1, end=2, probability=.9)
    rough_alignment.save(mp3, [SimpleNamespace(end=2, words=[word])], 3)
    song.write_bytes(mp3.read_bytes())
    assert rough_alignment.read(song)["segments"][0]["words"][0]["word"] == "Ejemplo"
    song.write_bytes(b"otra toma")
    assert rough_alignment.read(song) is None
