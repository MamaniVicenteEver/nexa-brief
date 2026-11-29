"""Adaptador del noticiero (Resumen geopolitico · Atlas noticiero) para el modo asistente.

Fuente unica: el kit del diseno. Las instrucciones salen de sus documentos (`designs/docs.py` lee las secciones
que indica `agente.json`), las piezas disponibles salen de su catalogo (`componentes.json`) y el control de calidad
es su validador (`tools/check.py`) mas el contrato del Showcase (`prepare_scene`). El asistente no escribe codigo ni
JSON de escena: entrega el plan (que piezas y en que palabra de la voz) y el servidor arma la escena con la
biblioteca del propio kit.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from src.config.settings import settings
from src.core.agente import catalog, flow
from src.core.agente.designs import docs
from src.core.agente import publication
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc

NAME = "noticiero"
DESIGN = "sandbox-a476d9552a6cf43f01c78eb8"
# La publicación (paquete v2) la entrega la IA en su propia etapa, con su contexto.
PUBLISHES_BY_STAGE = True
BACKGROUND_MEDIA = True
STRICT_REVIEW = True
REVIEW_FORMATS = ("16x9", "9x16")
COMMON = {"type", "t", "out", "dur", "exit", "x", "y", "at", "dx", "dy", "scale", "scalePortrait", "scaleLandscape",
          "font", "weight", "color", "upper", "tracking"}
EXCLUDED_TYPES = {"flag-fill"}          # necesita revision visual propia (FLAG_FILL.md): no se ofrece al asistente
_ID = re.compile(r"^[a-z][a-z0-9_]{1,29}$")
_PLACE_KEYS = ("at", "from", "to")
_TOLERANCE_BEFORE, _TOLERANCE_AFTER = 1.0, 0.3
_MAX_ERRORS = 30


# ── contrato y kit ───────────────────────────────────────────────────────────

def _entry() -> dict:
    found = catalog.design(DESIGN)
    if found is None:
        raise StageError([{"campo": "diseno", "problema": "not available"}], "ERR_NOT_FOUND")
    return found


def _contract_path() -> Path:
    return settings.templates_dir / _entry()["contrato"]


def contract() -> dict:
    return json.loads(_contract_path().read_text(encoding="utf-8"))


def kit() -> Path:
    return _contract_path().parent


def _module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _check_module():
    return _module("noticiero_check", kit() / "tools" / "check.py")


def _scene_lib():
    sys.path.insert(0, str(kit() / "tools"))
    try:
        return _module("noticiero_escena_lib", kit() / "tools" / "escena_lib.py")
    finally:
        sys.path.remove(str(kit() / "tools"))


def _kit_dir() -> Path:
    from src.core.explainer.producer import KIT_DIR
    return KIT_DIR


# ── pedido ───────────────────────────────────────────────────────────────────

def characters() -> list[dict]:
    return []


def styles() -> dict:
    from src.core.explainer import native_production as native
    return native.service().styles(DESIGN)


def durations() -> dict:
    return {"fija_s": contract()["limites"]["voz"]["duracion_s"], "nota": "duration must stay within the range set by the design"}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    return None, False, []


async def create(producer, *, category, design, topic, description, minutes, short, character, style=None,
                 creation_key=None, request_digest=None) -> dict:
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description, agent="claude",
        minutes=None, short_test=False, character_id=None, estilo=style, auto_record=False, not_before=flow.FAR_FUTURE,
        **flow.creation_options(creation_key, request_digest),
    )
    # El noticiero tiene estilo propio: sin arco narrativo ni nivel de titulo (GUION.md).
    await producer._update(rec["production_id"], narrative_id=None, title_level=None, target_minutes=3.0)
    rec = await flow.open_record(producer, producer.get(rec["production_id"]))
    root = root_of(producer, rec)
    from src.core.explainer import native_production as native
    native.scaffold(rec, root)
    producer._prepare_video(rec, root)
    (root / "work/voice.json").write_bytes((kit() / "voz.json").read_bytes())
    return rec


def research_limits() -> dict:
    return contract()["limites"]["investigacion"]


def media_limits() -> dict:
    limits = contract()["limites"]["medios"]
    return {**limits, "imagenes_por_llamada": 12}


# ── instrucciones por etapa (texto de los documentos del kit) ────────────────

def _docs(stage: str) -> str:
    from src.core.agente.designs.english_guidance import translate_guidance

    out = []
    for item in contract()["documentos"].get(stage, []):
        text = docs.read(kit() / item["doc"], item["secciones"], item.get("excluir"))
        if text:
            out.append(text)
    return translate_guidance(NAME, stage, "\n\n".join(out))


def _base(rec: dict) -> str:
    return (f"Video about «{rec['topic']}». Request details: {rec.get('description') or 'none'}. "
            f"Today is {date.today().isoformat()}. Produce the editorial content in Latin American Spanish. A new video contains "
            "only researched data: every fact, figure, name, position and date must come from research within the requested time window; "
            "do not reuse style examples.")


def brief(rec: dict, stage: str, root=None) -> dict:
    if stage == "publicacion":
        return brief_publication(rec, root)
    c = contract()
    lim = c["limites"]
    base = _base(rec)
    if stage == "investigacion":
        return {"etapa": stage, "instrucciones": base + (
            " Research the news within the requested window using web search and submit a Markdown document structured as the ledger "
            "described below: candidates with their scores and selected stories in order; each fact with its figure, date, sources and "
            "status (confirmed, provisional or disputed); people with their verified current positions; and places with longitude and latitude. "
            "Also submit the sources with title, link and publication date; do not invent sources.\n\n" + _docs("investigacion")),
            "limites": lim["investigacion"]}
    if stage == "guion":
        g = lim["guion"]
        return {"etapa": stage, "instrucciones": base + (
            " Write the summary script as spoken text, with one segment per story or part of a story. For each segment submit only its "
            "id and text: the design sets tone, intensity and voice. Publication (titles, thumbnails, description and tags) is submitted "
            "later in its own stage; do not write it here.\n\n" + _docs("guion")),
            "limites": {"segmentos": g["segmentos"], "palabras_total": g["palabras"],
                        "palabras_por_segmento_max": g["palabras_por_segmento_max"]}}
    if stage == "medios":
        m = lim["medios"]
        return {"etapa": stage, "instrucciones": base + (
            " Find the images needed for each story and submit a direct URL for each one (JPG, PNG or WEBP). Use only freely usable sources "
            "or licenses permitting publication, and provide the license and credit. Each image needs a short lowercase id and a description "
            "of what it actually shows; for a portrait, identify the person and their position.\n\n" + _docs("medios")),
            "limites": {"imagenes_min": m["imagenes_min"], "imagenes_max": m["imagenes_max"], "peso_max_mb": 15,
                        "formatos": ["jpg", "png", "webp"], "id": "letras minusculas, numeros y guiones, 3 a 40"}}
    return {"etapa": stage, "instrucciones": base + (
        " Compose the visual plan for the summary: for each script segment select catalog components that show what it says, including their "
        "fields and the spoken word (anchor) where they enter. A component enters at a time in seconds or at a word in that segment prefixed "
        "with @ (for example \"@democratas\", \"@250\", \"@democratas+0.4\"; if the word repeats, \"@palabra#2\" is its second occurrence). "
        "If `out` is omitted, the component exits when the next segment starts. Declare places with longitude and latitude and custom regions "
        "as lists of map countries or states. Refer to images by id in `src`. The server assembles and validates the scene and returns errors "
        "and warnings with their locations in the plan for correction.\n\n" + _docs("escenas")),
        "limites": {"formato_del_plan": PLAN_EXAMPLE, "campos_comunes": COMMON_FIELDS, "piezas": catalog_view(),
                    "camara": c["camara"], "estilos_de_resaltado": ["blue", "white", "red", "yellow", "orange", "green",
                                                                    "hatch-red", "hatch-orange"]}}


PLAN_EXAMPLE = {
    "lugares": {"Washington": [-77.04, 38.9], "Kiev": [30.52, 50.45]},
    "regiones": {"UE27": ["AT", "BE", "BG"]},
    "cierre": {"tipo": 1},
    "segmentos": [{
        "id": "s01",
        "camara": [{"t": 0, "center": [-32, 14], "span": 125, "pitch": 0}],
        "piezas": [
            {"tipo": "highlight", "region": "US", "style": "blue", "t": 0.4},
            {"tipo": "topic", "text": "3 NOV · ELECCIONES", "slot": 0, "dot": "white", "t": "@democratas"},
            {"tipo": "counter", "value": 252, "label": "ESCAÑOS", "color": "blue", "t": "@252", "x": 0.27, "y": 0.64},
            {"tipo": "portrait", "src": "id-de-imagen", "name": "Nombre", "role": "Cargo", "at": "Washington", "t": "@presidente"}]}],
}

COMMON_FIELDS = {
    "t": "entry time: seconds or voice anchor (required)", "out": "exit time: seconds or anchor; defaults to the start of the next segment",
    "dur": "entry duration (s)", "exit": "exit duration (s)", "x/y": "fixed position as a fraction of the frame",
    "at": "place declared in `lugares` (v1) or `places` (v2), or [longitude, latitude]; replaces x,y", "dx/dy": "offset in design pixels",
    "scale/scalePortrait/scaleLandscape": "size multipliers", "color": "theme name (blue, red, yellow, green, orange, white) or hex",
    "font/weight/upper/tracking": "typography; inherits the theme by default",
}


def _components() -> list[dict]:
    return json.loads((kit() / contract()["catalogo"]).read_text(encoding="utf-8"))["components"]


def _by_type() -> dict[str, dict]:
    """tipo de pieza -> {target, resumen, params (union de las variantes), ejemplo}."""
    out: dict[str, dict] = {}
    for comp in _components():
        component_type = comp["params"].get("type", {}).get("default")
        if not component_type or component_type in EXCLUDED_TYPES:
            continue
        row = out.setdefault(component_type, {"target": comp["target"], "resumen": comp["summary"], "uso": comp.get("uso", ""),
                                    "params": {}, "ejemplo": comp.get("demo")})
        for key, spec in comp["params"].items():
            row["params"].setdefault(key, spec)
    return out


def catalog_view() -> list[dict]:
    """Lo que ve el asistente de cada pieza: para que sirve, campos propios y un ejemplo (sale del catalogo del motor)."""
    view = []
    for component_type, row in _by_type().items():
        fields = {}
        for key, spec in row["params"].items():
            if key in COMMON:
                continue
            default = spec.get("default")
            fields[key] = f"{spec.get('type')}" + (f" = {json.dumps(default, ensure_ascii=False)}" if default is not None else "") + \
                          f" · {spec.get('description', '')}"[:110]
        view.append({"tipo": component_type, "para_que": row["resumen"], "campos": fields,
                     "ejemplo": {k: v for k, v in (row["ejemplo"] or {}).items() if k != "type"} | {"tipo": component_type}})
    return view


def scene_context(root: Path, rec: dict) -> dict:
    ranges = _segment_ranges(root)
    return {"segmentos": [{"segmento": sid, "inicio_s": round(t0, 1), "fin_s": round(t1, 1)} for sid, t0, t1 in ranges],
            "duracion_s": round(_voice_end(root), 1),
            "imagenes_disponibles": sorted(p.stem for p in (root / "assets/media").glob("*.jpg"))}


# ── etapa 2: guion ───────────────────────────────────────────────────────────

def _run_check(root: Path, *, late: bool, allow_style: bool = False) -> tuple[list[str], list[str], dict | None]:
    """Ejecuta el validador del kit (tools/check.py): (errores, avisos, resumen)."""
    cmd = [sys.executable, str(kit() / "tools/check.py"), str(root)] + (["--tarde"] if late else [])
    if allow_style:
        cmd.append("--permitir-estilo")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    errors, warnings, summary = [], [], None
    for line in result.stdout.splitlines():
        if line.startswith("E "):
            errors.append(line[2:].strip())
        elif line.startswith("A "):
            warnings.append(line[2:].strip())
        elif line.startswith("RESUMEN "):
            try:
                summary = json.loads(line[8:])
            except ValueError:
                pass
    if result.returncode not in (0, 1):
        raise RuntimeError("check fallo: " + result.stderr[-300:])
    return errors, warnings, summary


_PUBLIC = [(re.compile(r"assets/media/credits\.json \(o CREDITS\.md\)|credits\.json|CREDITS\.md"), "los creditos de las imagenes"),
           (re.compile(r"lyrics\.json"), "la voz"), (re.compile(r"scene\.places"), "lugares"),
           (re.compile(r"scene\.regions"), "regiones"), (re.compile(r"song-outro\.mp3|song\.qc\.json|song\.mp3"), "el audio"),
           (re.compile(r"assets/"), ""), (re.compile(r"tools/\S+|voz\.py|medios\.py|nuevo\.py"), "")]


def _public(message: str) -> str:
    for pattern, repl in _PUBLIC:
        message = pattern.sub(repl, message)
    return re.sub(r"\s+", " ", message).strip()[:300]


async def deliver_script(producer, rec, segments, publication) -> dict:
    c = contract()
    fixed, lim = c["fijo"], c["limites"]["guion"]
    root = root_of(producer, rec)
    errors: list[dict] = []
    rows, seen = [], set()
    for i, seg in enumerate(segments):
        sid, text = str(seg.get("id", "")), clean(str(seg.get("text", "")), f"segmentos[{i}].text", max_len=2500)
        if not _ID.fullmatch(sid) or sid in seen:
            errors.append({"campo": f"segmentos[{i}].id", "problema": "invalid or duplicate ID"})
        seen.add(sid)
        words = len(text.split())
        if words > lim["palabras_por_segmento_max"]:
            errors.append({"campo": f"segmentos[{i}].text",
                           "problema": f"{words} words; maximum {lim['palabras_por_segmento_max']} per segment (split the story)"})
        rows.append({"id": sid, "tone": fixed["tono"], "intensity": fixed["intensidad"], "text": text})
    total = sum(len(r["text"].split()) for r in rows)
    low, high = lim["segmentos"]
    if not low <= len(rows) <= high:
        errors.append({"campo": "segmentos", "problema": f"{len(rows)} segments; submit between {low} and {high}"})
    low, high = lim["palabras"]
    if not low <= total <= high:
        errors.append({"campo": "segmentos", "problema": f"{total} words total; use between {low} and {high}"})
    if errors:
        raise StageError(errors)
    backup = {"assets/script.json": (root / "assets/script.json").read_bytes()}
    try:
        script_path = root / "assets/script.json"
        script = json.loads(script_path.read_text())
        script.update(segments=rows, voice=fixed["voz"], language="es")
        script_path.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        problems = [_public(m) for m in _run_check(root, late=True)[0]]
    except StageError:
        _restore(root, backup)
        raise
    if problems:
        _restore(root, backup)
        raise StageError([{"campo": "guion", "problema": p} for p in problems])
    return await flow.start_audio(producer, rec)


def _restore(root: Path, backup: dict) -> None:
    for name, data in backup.items():
        if data is None:
            (root / name).unlink(missing_ok=True)
        else:
            (root / name).write_bytes(data)


# ── voz, transcripcion y silencio de cierre (mecanico) ───────────────────────

async def audio(producer, production_id: str) -> None:
    from src.core.explainer.native_production import command
    from src.core.explainer.producer import _script_hash, _write_phase, host_timeout_seconds
    c = contract()
    rec = producer.get(production_id)
    root, log = root_of(producer, rec), Path(rec["log_path"])
    log.parent.mkdir(parents=True, exist_ok=True)
    digest, timeout, tools = _script_hash(root), host_timeout_seconds(rec.get("target_minutes")), _kit_dir() / "tools"
    await command([sys.executable, tools / "narrate.py", root / "assets/script.json", root / "assets/song",
                   "--design", root / "work/voice.json"], log, timeout)
    qc = json.loads((root / "assets/song.qc.json").read_text())
    vox = c["limites"]["voz"]
    wpm, wer = float(qc.get("wpm") or 0), float(qc.get("wer_aprox", 1))
    if qc.get("voice") != c["fijo"]["voz"] or wer > vox["wer_max"] or not vox["palabras_por_minuto"][0] <= wpm <= vox["palabras_por_minuto"][1]:
        await _back_to_script(producer, production_id,
                              f"The voice is outside tolerance ({wpm:.0f} words per minute, error {wer:.2f}). "
                              "Adjust the script with shorter phrases and clear names, then resubmit it.")
        return
    _write_phase(root, "voice_ready", digest)
    duration = cc._audio_duration(root)
    low, high = vox["duracion_s"]
    if not low <= duration <= high:
        words = len(" ".join(s["text"] for s in json.loads((root / "assets/script.json").read_text())["segments"]).split())
        await _back_to_script(producer, production_id,
                              f"The narration lasted {duration:.0f} seconds with {words} words; it must last {low}–{high} seconds. "
                              "Rewrite the script to the appropriate length.")
        return
    await command([sys.executable, tools / "transcribe.py", root / "assets/song.mp3", root / "assets/script.json",
                   root / "assets/lyrics.json"], log, timeout)
    if not (root / "assets/lyrics.json").exists():
        raise ValueError("transcript missing")
    await command(["ffmpeg", "-y", "-loglevel", "error", "-i", root / "assets/song.mp3", "-af",
                   f"apad=pad_dur={c['fijo']['silencio_cierre_s']}", "-c:a", "libmp3lame", "-b:a", "192k",
                   root / "assets/song-outro.mp3"], log, 120)
    config_path = root / "assets/config.json"
    config = json.loads(config_path.read_text())
    config["configs"][0]["audio"] = {"src": "assets/song-outro.mp3"}
    cc._json(config_path, config)
    _write_phase(root, "storyboard", digest)
    await producer._update(production_id, agente_audio="ready", phase="medios")


async def _back_to_script(producer, production_id: str, message: str) -> None:
    await producer._update(production_id, agente_stage="guion", agente_wait="input", agente_audio="none", phase="guion",
                           agente_msg=message)


# ── etapa 4: plan visual -> escena ───────────────────────────────────────────

def _lyric_words(root: Path) -> list[dict]:
    lyrics = json.loads((root / "assets/lyrics.json").read_text())
    return [w for s in lyrics.get("segments", []) for w in s.get("words", [])]


def _voice_end(root: Path) -> float:
    lyrics = json.loads((root / "assets/lyrics.json").read_text())
    return float(lyrics.get("metadata", {}).get("duration") or lyrics["segments"][-1]["end"] + 2)


def _segment_ranges(root: Path) -> list[tuple[str, float, float]]:
    """(id, inicio, fin) de cada segmento segun la voz; mismo conteo de palabras que usa check.py."""
    words = _lyric_words(root)
    script = json.loads((root / "assets/script.json").read_text())
    out, pos = [], 0
    for seg in script["segments"]:
        n = len(seg["text"].split())
        first, last = min(pos, len(words) - 1), min(pos + n - 1, len(words) - 1)
        out.append((seg["id"], float(words[first]["start"]), float(words[last]["end"])))
        pos += n
    return out


def _segment_word_groups(root: Path, words: list[dict] | None = None) -> list[list[dict]]:
    """Spoken word slices per script segment, aligned with the plan validator."""
    words = _lyric_words(root) if words is None else words
    script = json.loads((root / "assets/script.json").read_text())
    groups, position = [], 0
    for segment in script["segments"]:
        count = len(segment["text"].split())
        groups.append(words[position:position + count])
        position += count
    return groups


def _segment_start_times(root: Path) -> dict[str, float]:
    """Inicio de cada segmento con el id que usa el asistente (s01, s02...) y con el id del guion."""
    out: dict[str, float] = {}
    for i, (sid, t0, _t1) in enumerate(_segment_ranges(root), start=1):
        out[f"s{i:02d}"] = t0
        out[sid] = t0
    return out


def _video_category(root: Path) -> str:
    """Categoria del video, la que usa la revision de la app; la del contrato solo es respaldo."""
    from src.core.explainer.catalog import load_video
    video = load_video(root)
    if video is not None and video.category_path:
        return video.category_path.split("/")[0]
    return contract()["publicacion"]["categoria"]


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _kind_ok(value, declared: str) -> bool:
    checks = {"number": _is_number, "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
              "string": lambda v: isinstance(v, str), "boolean": lambda v: isinstance(v, bool),
              "array": lambda v: isinstance(v, list), "object": lambda v: isinstance(v, dict)}
    return value is None or any(checks.get(kind, lambda v: True)(value) for kind in declared.split("|"))


class _SceneBuilder:
    """Valida el plan del asistente contra el catalogo y lo convierte con la biblioteca del kit."""

    def __init__(self, root: Path, rec: dict):
        self.root, self.rec = root, rec
        self.errors: list[dict] = []
        self.types = _by_type()
        self.lib = _scene_lib()
        self.check = _check_module()
        self.words = _lyric_words(root)
        self.timer = self.check.make_timer(self.words)
        self.segment_timers = [self.check.make_timer(group) for group in _segment_word_groups(root, self.words)]
        self.ranges = _segment_ranges(root)
        self.media = {p.stem for p in (root / "assets/media").glob("*.jpg")}
        geo = kit().parent / "data" / "geo"
        self.geo_ids = {f["properties"]["id"] for name in ("admin0", "admin1")
                        for f in json.loads((geo / f"{name}.geojson").read_text())["features"]}
        self.places: dict = {}
        self.prov = {"hud": [], "hl": [], "arc": [], "camera": []}

    def err(self, field: str, problem: str) -> None:
        if len(self.errors) < _MAX_ERRORS:
            self.errors.append({"campo": field, "problema": problem})

    # -- tiempos
    def _time(self, field: str, value, window: tuple[float, float] | None,
              segment_index: int | None = None) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            self.err(field, "time must be a number of seconds or a voice anchor such as \"@word\"")
            return None
        local_anchor = (
            window is not None and segment_index is not None
            and isinstance(value, str) and value.strip().startswith("@")
        )
        timer = self.segment_timers[segment_index] if local_anchor else self.timer
        resolved = timer(value)
        if resolved is None:
            self.err(field, f"anchor {value!r} is not a spoken word; use a word from that segment")
            return None
        if window and not window[0] - _TOLERANCE_BEFORE <= resolved <= window[1] + _TOLERANCE_AFTER:
            self.err(field, f"enters at {resolved:.1f} s but the segment spans {window[0]:.1f}-{window[1]:.1f} s; anchor to a word in this segment")
            return None
        return resolved

    # -- partes
    def set_places(self, raw) -> None:
        if raw is None:
            return
        if not isinstance(raw, dict) or len(raw) > 80:
            return self.err("lugares", "object {name: [longitude, latitude]}, up to 80")
        for name, coords in raw.items():
            ok = (isinstance(coords, list) and len(coords) == 2 and all(_is_number(v) for v in coords)
                  and -180 <= coords[0] <= 180 and -90 <= coords[1] <= 90)
            if not ok or not re.fullmatch(r"[^\x00-\x1f<>]{1,40}", str(name)):
                self.err(f"lugares.{name}", "use valid [longitude, latitude] values and a name of up to 40 characters")
            else:
                self.places[name] = coords

    def set_regions(self, raw, scene) -> None:
        if raw is None:
            return
        if not isinstance(raw, dict) or len(raw) > 40:
            return self.err("regiones", "object {name: [country or state IDs]}, up to 40")
        for name, ids in raw.items():
            if not isinstance(ids, list) or not ids or len(ids) > 120 or not all(isinstance(i, str) for i in ids):
                self.err(f"regiones.{name}", "list of country IDs (ISO2, for example ES) or state IDs (US-TX)")
                continue
            unknown = [i for i in ids if i not in self.geo_ids]
            if unknown:
                self.err(f"regiones.{name}", f"unknown map IDs: {', '.join(unknown[:6])}")
                continue
            scene.region_union(name, ids)

    # Compatibility for code that imported the former private builder.
    lugares = set_places
    regiones = set_regions

    def piece(self, raw, field: str, window, next_start, scene, seg_i: int, p_i: int) -> None:
        if not isinstance(raw, dict):
            return self.err(field, "each piece must be an object with `type` (or `tipo` in v1)")
        component_type = raw.get("tipo")
        spec = self.types.get(component_type)
        if spec is None:
            return self.err(f"{field}.tipo", f"unknown piece {component_type!r}; use a catalog type")
        params = {k: v for k, v in raw.items() if k != "tipo"}
        for key, value in params.items():
            declared = spec["params"].get(key)
            if declared is None or key == "type":
                self.err(f"{field}.{key}", f"field not allowed in {component_type}")
            elif not _kind_ok(value, declared.get("type", "")):
                self.err(f"{field}.{key}", f"must be {declared.get('type')}")
        if "t" not in params:
            self.err(f"{field}.t", "required: seconds or a voice anchor")
            return
        t = self._time(f"{field}.t", params["t"], window, seg_i)
        out = params.get("out")
        if out is not None:
            resolved_out = self._time(f"{field}.out", out, None)
            if resolved_out is not None:
                params["out"] = resolved_out
        elif next_start is not None:
            params["out"] = round(next_start, 2)
        if "src" in params and params["src"] is not None:
            if params["src"] not in self.media:
                self.err(f"{field}.src", f"image {params['src']!r} was not submitted; use an available image ID")
            else:
                params["src"] = f"media/{params['src']}.jpg"
        for key in _PLACE_KEYS:
            value = params.get(key)
            if isinstance(value, str) and value not in self.places:
                self.err(f"{field}.{key}", f"place {value!r} is not declared in `places` (`lugares` in v1)")
        if component_type == "highlight":
            region = params.get("region")
            if region is None or (region not in scene.regions and region not in self.geo_ids):
                self.err(f"{field}.region", f"unknown region {region!r}; use a map ID or a region declared in `regions` (`regiones` in v1)")
        if t is None or len(self.errors) >= _MAX_ERRORS:
            return
        # Store seconds so the renderer cannot reinterpret a repeated anchor
        # against the entire voice and choose a different occurrence.
        start = t
        params.pop("t", None)
        end = params.pop("out", None)
        if spec["target"] == "layers":
            if component_type == "highlight":
                scene.H(params.pop("region", None), params.pop("style", "blue"), start, end, params.pop("dur", 0.8),
                        params.pop("border", True))
                scene.hl[-1].update(params)
                self.prov["hl"].append((seg_i, p_i))
            elif component_type == "arc":
                scene.arco(params.pop("from", None), params.pop("to", None), start, end, **params)
                self.prov["arc"].append((seg_i, p_i))
            else:
                scene.capa(component_type, start, end, **params)
                self.prov["hl"].append((seg_i, p_i))
        else:
            scene.U(component_type, start, end, **params)
            self.prov["hud"].append((seg_i, p_i))

    def camera(self, raw, field: str, window, scene, seg_i: int, c_i: int, allowed: list[str]) -> None:
        if not isinstance(raw, dict):
            return self.err(field, "each camera must be an object with `t`")
        for key in raw:
            if key not in allowed:
                self.err(f"{field}.{key}", "camera field not allowed")
        for key in ("focus", "center"):
            value = raw.get(key)
            if isinstance(value, str) and value not in self.places and value not in self.geo_ids:
                self.err(f"{field}.{key}", f"place {value!r} is not declared in `places` (`lugares` in v1)")
        if "t" not in raw:
            return
        t = self._time(f"{field}.t", raw["t"], window, seg_i)
        if t is None:
            return
        scene.cam(t, **{k: v for k, v in raw.items() if k != "t"})
        self.prov["camera"].append((seg_i, c_i))

    def build(self, plan: dict, fixed: dict, allowed_camera: list[str]):
        if not isinstance(plan, dict):
            raise StageError([{"campo": "escenas", "problema": "the plan must be an object"}])
        for key in plan:
            if key not in {"lugares", "regiones", "cierre", "segmentos"}:
                self.err(key, "field not allowed in the plan")
        scene = self.lib.Escena(self.root, fin_voz=_voice_end(self.root), cierre=fixed["cierre"], estilo=fixed["estilo"])
        self.set_places(plan.get("lugares"))
        scene.lugares(self.places)
        self.set_regions(plan.get("regiones"), scene)
        close = plan.get("cierre") or {}
        if not isinstance(close, dict) or close.get("tipo", fixed["cierre"]) not in (1, 2) or set(close) - {"tipo", "lineas", "meta"}:
            self.err("cierre", "object {type: 1 or 2, lines: [{text}], meta: text}; use tipo/lineas in v1")
            close = {}
        scene.cierre = close.get("tipo", fixed["cierre"])
        segments = plan.get("segmentos")
        if not isinstance(segments, list):
            self.err("segmentos", "list with one item per script segment")
            segments = []
        wanted = [sid for sid, *_ in self.ranges]
        if [s.get("id") if isinstance(s, dict) else None for s in segments] != wanted:
            self.err("segmentos", f"one item per script segment, in order: {', '.join(wanted)}")
        starts = [t0 for _sid, t0, _t1 in self.ranges]
        for i, seg in enumerate(segments[:len(wanted)]):
            if not isinstance(seg, dict) or set(seg) - {"id", "camara", "piezas"}:
                self.err(f"segmentos[{i}]", "object with id, camera (list) and pieces (list); use camara/piezas in v1")
                continue
            window = (self.ranges[i][1], self.ranges[i][2])
            next_start = starts[i + 1] if i + 1 < len(starts) else None
            for j, cam in enumerate(seg.get("camara") or []):
                self.camera(cam, f"segmentos[{i}].camara[{j}]", window, scene, i, j, allowed_camera)
            for j, piece in enumerate(seg.get("piezas") or []):
                self.piece(piece, f"segmentos[{i}].piezas[{j}]", window, next_start, scene, i, j)
        if segments and not any(isinstance(s, dict) and s.get("camara") for s in segments[:1]):
            self.err("segmentos[0].camara", "the first segment is missing its initial camera (t: 0)")
        if self.errors:
            raise StageError(self.errors)
        return scene, {"titulo_cierre": close.get("lineas"), "meta_cierre": close.get("meta")}

    def locate(self, message: str) -> str:
        """Cambia hud[i] / layers[i] / camera[i] por su lugar en el plan."""
        layers = self.prov["hl"] + self.prov["arc"]

        def where(rows, index):
            if int(index) < len(rows):
                seg, item = rows[int(index)]
                return seg, item
            return None

        def sub(kind, rows, label):
            def repl(match):
                found = where(rows, match.group(1))
                return f"segmentos[{found[0]}].{label}[{found[1]}]" if found else "el cierre"
            return repl

        message = re.sub(r"hud\[(\d+)\]", sub("hud", self.prov["hud"], "piezas"), message)
        message = re.sub(r"layers\[(\d+)\]", sub("layers", layers, "piezas"), message)
        message = re.sub(r"camera\[(\d+)\]", sub("camera", self.prov["camera"], "camara"), message)
        return _public(message)


def assemble(root: Path, rec: dict, plan: dict) -> tuple[dict, dict, list[str], dict | None]:
    """Plan -> escena armada y validada: (escena preparada, config, avisos, resumen). Si falla deja los archivos como estaban."""
    from src.core.explainer import native_production as native
    from src.core.showcase.ports import ShowcaseInvalid
    from src.core.showcase.prepare import prepare_scene
    c = contract()
    builder = _SceneBuilder(root, rec)
    fixed = {**c["fijo"], "estilo": rec.get("estilo") or c["fijo"]["estilo"]}
    scene, closing = builder.build(plan, fixed, c["camara"])
    scene_path, config_path = root / "assets/scene.json", root / "assets/config.json"
    backup = {p: (root / p).read_bytes() if (root / p).exists() else None for p in ("assets/scene.json", "assets/config.json")}
    scene.escribir(titulo_cierre=closing["titulo_cierre"], meta_cierre=closing["meta_cierre"])
    try:
        errors, warnings, summary = _run_check(root, late=False, allow_style=fixed["estilo"] != "original")
        if errors:
            raise StageError([{"campo": "escenas", "problema": builder.locate(m)} for m in errors[:_MAX_ERRORS]])
        prepared = prepare_scene(native.service(), rec["design"], estilo=rec["estilo"], scene=json.loads(scene_path.read_text()),
                                 config=json.loads(config_path.read_text()), format="16x9")
    except StageError:
        _restore(root, backup)
        raise
    except ShowcaseInvalid as exc:
        _restore(root, backup)
        raise StageError([{"campo": "escenas", "problema": str(exc)[:300]}]) from None
    return prepared, [builder.locate(m) for m in warnings], summary


async def deliver_scene(producer, rec, plan: dict) -> dict:
    from src.core.explainer.producer import _script_hash, _write_phase
    root = root_of(producer, rec)
    if rec.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "voice preparation is still running"}], "ERR_WRONG_STAGE")
    prepared, warnings, summary = await asyncio.to_thread(assemble, root, rec, plan)
    cc._json(root / "assets/scene.json", prepared["scene"])
    cc._json(root / "assets/config.json", prepared["config"])
    _write_phase(root, "scene_ready", _script_hash(root))
    cc._json(root / "work/native-validation.json", {"errors": [], "warnings": warnings, "summary": summary})
    duration = float(prepared["scene"].get("duration") or 0)
    from src.core.explainer import native_production as native
    native.write_news_index(root)  # la entrada HTML siempre viene de la plantilla del kit
    started = await flow.start_post(producer, rec, root, duration=duration)
    return {**started, "duracion_s": round(duration, 1), "resumen": summary, "avisos": warnings[:20]}


def progress(root: Path) -> list[dict]:
    path = root / "assets/scene.json"
    if not path.is_file():
        return []
    hud = json.loads(path.read_text()).get("hud", [])
    return [{"n": i + 1, "segundo": row.get("t"), "titular": row.get("text", ""), "pose": None}
            for i, row in enumerate(h for h in hud if h.get("type") == "topic")]


def _read_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def brief_publication(rec: dict, root: Path | None) -> dict:
    """Etapa de publicación: reglas vigentes, componentes de miniatura, medios, segmentos y ejemplo."""
    if root is None:
        raise StageError([{"campo": "job", "problema": "the video folder is missing"}], "ERR_WRONG_STAGE")
    publication_contract = contract()["publicacion"]
    script_segments = _read_json(root / "assets/script.json", {}).get("segments", [])
    segment_starts = _segment_start_times(root)
    segments = [{"segmento": f"s{i:02d}", "inicio_s": round(segment_starts.get(f"s{i:02d}", 0.0), 1), "texto": str(segment.get("text", ""))[:140]}
                for i, segment in enumerate(script_segments, start=1)]
    context = publication.publication_context(
        root, design_id=DESIGN, category=_video_category(root),
        example_payload=publication_contract["ejemplo"], segments=segments)
    return {"etapa": "publicacion", "instrucciones": _base(rec) + (
        " Write the video publication: titles, thumbnails, description, tags and pinned comment. Use only the rules and media "
        "in this context; any figure written in digits must appear in the script; do not use emoji. Choose thumbnail A, B or C and complete "
        "the fields for each using its component from the context (`miniaturas` in v1, `thumbnail_components` in v2). Chapters: one starting segment per topic, the first is "
        "s01; the server calculates times. The server assembles sources and credits, so do not write them. "
        "Do not display or save the context, example or package to files: submit it only with the publication tool "
        "(`entregar_publicacion` in v1 or `v2_submit_publication` in v2). If the tool is unavailable, do not substitute a file; say so and stop."),
        "limites": context}


async def deliver_publication(producer, rec, body: dict) -> dict:
    root = root_of(producer, rec)
    manifest = _read_json(root / "manifest.json", {})
    segment_starts = _segment_start_times(root)
    return await publication.deliver(
        producer, rec, root, body, category=_video_category(root), design_id=DESIGN, segment_starts=segment_starts,
        duration=float(manifest.get("duration_seconds") or 0) or None,
        research=_read_json(root / "research.json", {}).get("sources", []),
        licenses=_read_json(root / "licencias.json", {}).get("medios", []))


# Historical Python imports continue to resolve during the migration.
_inicios_por_segmento = _segment_start_times
_categoria_del_video = _video_category
_leer_json = _read_json
brief_publicacion = brief_publication
_Plan = _SceneBuilder
