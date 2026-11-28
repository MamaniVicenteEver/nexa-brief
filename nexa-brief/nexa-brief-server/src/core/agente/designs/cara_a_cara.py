"""Adaptador de Cara a Cara para el modo asistente: instrucciones, validacion, voz y escena de este diseno.

El texto de las instrucciones es el mismo que ya usaba el flujo; aqui solo vive en el modulo de su diseno
y no en el flujo comun.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.config.settings import settings
from src.core.agente import flow
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc
from src.core.explainer import narrative

NAME = "cara-a-cara"


# ── pedido ───────────────────────────────────────────────────────────────────

def characters() -> list[dict]:
    out = []
    for character_id in sorted(cc.CHARACTERS):
        try:
            data = cc.identity(character_id)
        except (ValueError, OSError):
            continue
        out.append({"id": character_id, "nombre": data.get("nombre", character_id),
                    "tema": data.get("tema", ""), "personalidad": data.get("personalidad", [])})
    return out


def durations() -> dict:
    return {"prueba_corta_min": [2, 2], "normal_min": [5, 30]}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    """(minutos, prueba corta, errores): este diseno acepta 2 (prueba corta) o 5 a 30."""
    fields, short = [], False
    if minutes is not None:
        if minutes < 2:
            fields.append({"campo": "duracion_min", "problema": "minimo 2 (prueba corta) o 5 a 30"})
        elif minutes == 2:
            short = True
        elif minutes < 5:
            fields.append({"campo": "duracion_min", "problema": "usa 2 (prueba corta) o 5 a 30"})
    return minutes, short, fields


async def create(producer, *, category, design, topic, description, minutes, short, character) -> dict:
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description, agent="claude",
        minutes=minutes, short_test=short, character_id=character, auto_record=False,
        not_before=flow.FAR_FUTURE,
    )
    rec = await flow.open_record(producer, rec)
    root = root_of(producer, rec)
    cc.scaffold(rec, root)
    producer._prepare_video(rec, root)
    return rec


def research_limits() -> dict:
    return {"markdown_min_chars": 600, "markdown_max_chars": 20000, "fuentes_min": 3, "fuentes_max": 25}


def media_limits() -> dict:
    return {"imagenes_min": 4, "imagenes_max": 12, "imagenes_por_llamada": 12}


# ── instrucciones por etapa ──────────────────────────────────────────────────

def _words_range(rec) -> list[int]:
    spec = importlib.util.spec_from_file_location("kit_lengths", _kit_dir() / "tools" / "lengths.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    script = {"target_minutes": rec["target_minutes"], "design": cc.DESIGN,
              "format": "short_preparation" if rec.get("short_test") else "standard"}
    return module.of_script(script, cc.DESIGN)["words"]


def _kit_dir() -> Path:
    from src.core.explainer.producer import KIT_DIR
    return KIT_DIR


def _identity(rec) -> dict:
    return rec.get("character_identity") or cc.identity(rec["character_id"])


def brief(rec: dict, stage: str, root=None) -> dict:
    ident = _identity(rec)
    policy = json.loads((settings.templates_dir / "nodeactualidad/cara-a-cara/assets/guides/editorial-policy.json").read_text())
    base = (f"Video de «{rec['topic']}». Detalles del pedido: {rec.get('description') or 'ninguno'}. "
            "Todo en espanol latinoamericano.")
    if stage == "investigacion":
        return {"etapa": stage, "instrucciones": base + (
            " Investiga el tema con fuentes reales y escribe un documento en Markdown con: hechos verificables, cada cifra o dato "
            "con su fuente y fecha (las cifras importantes con dos fuentes independientes), lo que no se sabe todavia y lo que se "
            "descarta. No inventes datos ni fuentes. Entrega ademas la lista de fuentes con titulo y enlace."),
            "limites": {"markdown_min_chars": 600, "markdown_max_chars": 20000, "fuentes_min": 3, "fuentes_max": 25}}
    if stage == "guion":
        story = narrative.get_service().get(rec["narrative_id"]) if rec.get("narrative_id") else None
        acts = [{"id": a.id, "funcion": a.function} for a in story.spoken_acts] if story else []
        tones = story.voice.allowed_tones if story else {}
        question = None
        if story and story.checks.question_on_screen and story.question:
            question = {"acto": story.question.act, "max_palabras": story.question.screen_max_words,
                        "regla": "termina en ?; va en el campo on_screen_question de ese segmento"}
        words = _words_range(rec)
        return {"etapa": stage, "instrucciones": base + (
            f" Redacta el guion que dira {ident['nombre']} ({ident['tema']}). Objetivo: {ident['objetivo']} Publico: {ident['publico']} "
            f"Personalidad: {', '.join(ident['personalidad'])}. Estilo: {ident['estilo']} "
            f"Reglas editoriales: {policy['spoken']['all']} {policy['spoken'].get(ident['id'], '')} "
            "Escribe cada segmento como texto hablado (sin acotaciones), con los numeros escritos en palabras, sin saludo ni "
            "autopresentacion: entra directo al tema. Usa un segmento por acto, en el orden dado. Redacta tambien los textos de "
            "publicacion para cada plataforma, sin enlaces y sin hashtags obligatorios."),
            "limites": {"palabras_total": words, "titulo": flow.title_guide(rec), "actos": acts, "tone_exacto_por_acto": tones,
                        "pregunta_en_pantalla": question, "intensity": "numero entre 0 y 1",
                        "publicacion_max_caracteres": cc.PUBLICATION_LIMITS}}
    if stage == "medios":
        return {"etapa": stage, "instrucciones": base + (
            " Busca fotos reales y pertinentes para lo que dice cada parte del guion y entrega la direccion directa de cada imagen "
            "(JPG, PNG o WEBP). Solo fuentes de uso libre o con licencia que permita publicarlas (Wikimedia Commons, NASA, "
            "Pexels, Pixabay, Unsplash u otras), indicando licencia y credito. Cada imagen lleva un id corto y una descripcion de "
            "lo que muestra realmente. Entrega entre 6 y 10, repartidas por todo el guion; evita imagenes genericas sin relacion."),
            "limites": {"imagenes_min": 4, "imagenes_max": 12, "peso_max_mb": 15,
                        "formatos": ["jpg", "png", "webp"], "id": "letras minusculas, numeros y guiones, 3 a 40"}}
    poses = cc.visual_contract(rec["character_id"])["poses"]
    return {"etapa": stage, "instrucciones": base + (
        " Compón las escenas del video vertical con la presentadora. Define sujetos (cada uno usa una imagen ya entregada, por su id) "
        "y planos: cada plano indica en que momento empieza, si muestra uno o dos sujetos, cual, un titular corto y la pose de la "
        "presentadora. Cambia de plano cada 4 a 9 segundos, empieza en el segundo 0 y cubre toda la duracion. Los apoyos asignan "
        "una imagen a un sujeto durante unos segundos. Los momentos pueden ser segundos o una frase unica exacta del guion con @ "
        "delante. Incluye un plano con la imagen que muestra el hecho o fenomeno principal y, si el guion compara dos cosas, un plano que las ponga juntas. El servidor valida y te devuelve los errores por campo para que los corrijas."),
        "limites": {"planos_min": 12, "modo": ["duo", "single"], "focus": ["left", "right", "both"], "poses": poses,
                    "titular": "3 a 7 palabras", "fit": ["cover", "contain"],
                    "ejemplo": {"sujetos": [{"id": "uno", "titulo": "TEMA", "medio": "id-de-imagen"}],
                                "planos": [{"t": 0, "modo": "single", "focus": "left", "titular": "TITULAR CORTO", "pose": "talk",
                                            "sujetos": ["uno"]}],
                                "apoyos": [{"sujeto": "uno", "medio": "id-de-imagen", "at": 10, "dur": 5}]}}}


def scene_context(root: Path, rec: dict) -> dict:
    return {"transcripcion": flow.transcript_hint(root), "duracion_s": round(cc._audio_duration(root), 1),
            "imagenes_disponibles": sorted(p.stem for p in (root / "assets/media").glob("*.jpg"))}


# ── etapa 2: guion ───────────────────────────────────────────────────────────

def _apply_script(root: Path, rec: dict, segments: list[dict], publication: dict, sources: list[dict]):
    script_path = root / "assets/script.json"
    script = json.loads(script_path.read_text())
    out = []
    for i, seg in enumerate(segments):
        missing = [k for k in ("act", "tone", "intensity") if seg.get(k) in (None, "")]
        if missing:
            raise StageError([{"campo": f"segmentos[{i}].{k}", "problema": "obligatorio en este diseno"} for k in missing])
        row = {"id": seg["id"], "text": clean(seg["text"], f"segmentos[{i}].text", max_len=2500),
               "tone": clean(seg["tone"], f"segmentos[{i}].tone", max_len=80), "intensity": seg["intensity"],
               "act": seg["act"]}
        if seg.get("on_screen_question"):
            row["on_screen_question"] = clean(seg["on_screen_question"], f"segmentos[{i}].on_screen_question", max_len=120)
        out.append(row)
    script["segments"] = out
    script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pub = {k: clean(str(publication.get(k, "")), k, max_len=500) for k in cc.PUBLICATION_LIMITS}
    pub["sources"] = sources
    (root / "publish.json").write_text(json.dumps(pub, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return script


async def deliver_script(producer, rec, segments, publication) -> dict:
    from src.core.explainer.producer import _validate_script
    root = root_of(producer, rec)
    sources = []
    try:
        sources = json.loads((root / "research.json").read_text()).get("sources", [])
    except (OSError, ValueError):
        pass
    backup = {p: (root / p).read_bytes() for p in ("assets/script.json", "publish.json")}
    try:
        script = _apply_script(root, rec, segments, publication, sources)
        errors = _validate_script(root, rec.get("narrative_id"), rec.get("target_minutes"))
        errors += cc._voice_errors(script)
        errors += cc._publication_errors(root)
        opening = " ".join(s["text"] for s in script["segments"])[:220].casefold()
        if re.match(r"\s*[¡¿]?\s*(hola\b|bienvenid[oa]s?\b|soy\b|me llamo\b)", opening):
            errors.append("La apertura presenta al personaje en lugar de entrar al tema")
    except StageError:
        for p, data in backup.items():
            (root / p).write_bytes(data)
        raise
    if errors:
        for p, data in backup.items():
            (root / p).write_bytes(data)
        raise StageError([{"campo": "guion", "problema": e} for e in errors])
    return await flow.start_audio(producer, rec)


# ── voz y transcripcion (mecanico) ───────────────────────────────────────────

async def audio(producer, production_id: str) -> None:
    from src.core.explainer.native_production import command
    from src.core.explainer.producer import _script_hash, _write_phase, host_timeout_seconds
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    ident = _identity(rec)
    voice, digest = ident["voz"], _script_hash(root)
    design = {"voice": {"voice": voice["nombre"], "models": [voice.get("modelo", "gemini-3.8-flash-tts")],
                        "base": voice.get("direccion", "Español latinoamericano, directo y natural."),
                        "lead": 0.2, "tail": 0.5}}
    cc._json(root / "work/voice-design.json", design)
    timeout = host_timeout_seconds(rec.get("target_minutes"))
    kit = _kit_dir()
    await command([sys.executable, kit / "tools/narrate.py", root / "assets/script.json", root / "work/narration",
                   "--design", root / "work/voice-design.json", "--voice", voice["nombre"],
                   "--model", voice.get("modelo", "gemini-3.8-flash-tts"), "--lead", "0.2", "--tail", "0.5"], log, timeout)
    qc = json.loads((root / "work/narration.qc.json").read_text())
    if qc.get("voice") != voice["nombre"] or float(qc.get("wer_aprox", 1)) > 0.25:
        raise ValueError("qc de voz")
    shutil.copyfile(root / "work/narration.mp3", root / "assets/song.mp3")
    _write_phase(root, "voice_ready", digest)
    duration = cc._audio_duration(root)
    if not 90 <= duration <= 300:
        words = len(" ".join(s["text"] for s in json.loads((root / "assets/script.json").read_text())["segments"]).split())
        await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none", phase="guion",
                               agente_msg=(f"La narracion duro {duration:.0f} s con {words} palabras; debe durar entre 90 y 300 s "
                                           "(unas 130 palabras por minuto). Reescribe el guion con la extension adecuada."))
        return
    await command([sys.executable, kit / "tools/transcribe.py", root / "assets/song.mp3", root / "assets/script.json",
                   root / "assets/lyrics.json"], log, timeout)
    if not (root / "assets/lyrics.json").exists():
        raise ValueError("sin transcripcion")
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


# ── etapa 4: escenas ─────────────────────────────────────────────────────────

class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Sujeto(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,29}$")
    titulo: str = Field(min_length=1, max_length=60)
    medio: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")
    fit: Literal["cover", "contain"] = "cover"


class _Plano(_Strict):
    t: float | str
    modo: Literal["duo", "single"]
    focus: Literal["left", "right", "both"] = "both"
    titular: str = Field(min_length=1, max_length=80)
    pose: str = Field("talk", max_length=30)
    sujetos: list[str] = Field(default_factory=list, max_length=2)


class _Apoyo(_Strict):
    sujeto: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,29}$")
    medio: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")
    at: float | str
    dur: float = Field(gt=0, le=30)


class _Escenas(_Strict):
    sujetos: list[_Sujeto] = Field(min_length=2, max_length=12)
    planos: list[_Plano] = Field(min_length=12, max_length=80)
    apoyos: list[_Apoyo] = Field(default_factory=list, max_length=60)


def _shape(scene_in: dict) -> dict:
    try:
        return _Escenas.model_validate(scene_in).model_dump()
    except ValidationError as exc:
        raise StageError([{"campo": ".".join(str(p) for p in e["loc"]) or "escenas", "problema": e["msg"][:160]}
                          for e in exc.errors()[:20]]) from None


def _scene_files(root: Path, rec: dict, scene_in: dict) -> tuple[dict, dict]:
    poses = set(cc.visual_contract(rec["character_id"])["poses"])
    duration = cc._audio_duration(root)
    errors = []

    def media(mid: str, field: str) -> str:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", str(mid)) or not (root / f"assets/media/{mid}.jpg").is_file():
            errors.append({"campo": field, "problema": f"imagen '{mid}' no entregada"})
        return f"assets/media/{mid}.jpg"

    subjects = []
    for i, s in enumerate(scene_in.get("sujetos", [])):
        sid = s.get("id", "")
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,29}", sid):
            errors.append({"campo": f"sujetos[{i}].id", "problema": "formato invalido"})
        subjects.append({"id": sid, "title": clean(s.get("titulo", ""), f"sujetos[{i}].titulo", max_len=60),
                         "src": media(s.get("medio", ""), f"sujetos[{i}].medio"),
                         "fit": s.get("fit", "cover") if s.get("fit") in {"cover", "contain"} else "cover"})
    ids = {s["id"] for s in subjects}
    shots = []
    for i, p in enumerate(scene_in.get("planos", [])):
        if p.get("pose", "talk") not in poses:
            errors.append({"campo": f"planos[{i}].pose", "problema": f"usa una de {sorted(poses)}"})
        ref = [x for x in p.get("sujetos", [])]
        if any(x not in ids for x in ref):
            errors.append({"campo": f"planos[{i}].sujetos", "problema": "sujeto no definido"})
        shots.append({"t": p.get("t"), "mode": p.get("modo"), "focus": p.get("focus", "both"),
                      "headline": clean(p.get("titular", ""), f"planos[{i}].titular", max_len=80),
                      "pose": p.get("pose", "talk"), "character": rec["character_id"],
                      "subjects": [{"id": x} for x in ref]})
    overlays = []
    for i, a in enumerate(scene_in.get("apoyos", [])):
        if a.get("sujeto") not in ids:
            errors.append({"campo": f"apoyos[{i}].sujeto", "problema": "sujeto no definido"})
        overlays.append({"subject": a.get("sujeto"), "kind": "photo", "src": media(a.get("medio", ""), f"apoyos[{i}].medio"),
                         "at": a.get("at"), "dur": a.get("dur"), "shows": "", "media_review": ""})
    if errors:
        raise StageError(errors)
    scene = {"profile_id": cc.PROFILE, "end": duration, "subjects": subjects, "shots": shots}
    return scene, {"items": overlays}


async def deliver_scene(producer, rec, scene_in: dict) -> dict:
    from src.core.explainer.producer import _script_hash, _write_phase
    root = root_of(producer, rec)
    if rec.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "la voz sigue en proceso"}], "ERR_WRONG_STAGE")
    scene, overlays = _scene_files(root, rec, _shape(scene_in))
    backup = {p: (root / p).read_bytes() if (root / p).exists() else None for p in ("assets/scene.json", "assets/overlays.json")}
    cc._json(root / "assets/scene.json", scene)
    cc._json(root / "assets/overlays.json", overlays)
    try:
        review = cc.validate_prepared(rec, root, require_marker=False)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        for p, data in backup.items():
            if data is None:
                (root / p).unlink(missing_ok=True)
            else:
                (root / p).write_bytes(data)
        raise StageError([{"campo": "escenas", "problema": str(exc)[:300]}]) from None
    digest = _script_hash(root)
    _write_phase(root, "scene_ready", digest)
    cc._json(root / "work/native-validation.json", review)
    started = await flow.start_post(producer, rec, root, duration=review["duration_seconds"])
    return {**started, "planos": len(scene["shots"]), "duracion_s": round(review["duration_seconds"], 1)}


def progress(root: Path) -> list[dict]:
    path = root / "assets/scene.json"
    if not path.is_file():
        return []
    return [{"n": i + 1, "segundo": s.get("t"), "titular": s.get("headline", ""), "pose": s.get("pose")}
            for i, s in enumerate(json.loads(path.read_text()).get("shots", []))]
