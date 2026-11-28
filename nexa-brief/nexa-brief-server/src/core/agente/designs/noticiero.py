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
from src.core.agente import publicacion
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc

NAME = "noticiero"
DESIGN = "sandbox-a476d9552a6cf43f01c78eb8"
# La publicación (paquete v2) la entrega la IA en su propia etapa, con su contexto.
PUBLISHES_BY_STAGE = True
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
        raise StageError([{"campo": "diseno", "problema": "no disponible"}], "ERR_NOT_FOUND")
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


def durations() -> dict:
    return {"fija_s": contract()["limites"]["voz"]["duracion_s"], "nota": "la duracion la fija el diseno (unos 2:15 a 3:00)"}


def plan_request(minutes: float | None) -> tuple[float | None, bool, list[dict]]:
    return None, False, []


async def create(producer, *, category, design, topic, description, minutes, short, character) -> dict:
    rec = await producer.submit(
        category_path=category, design=design, topic=topic, description=description, agent="claude",
        minutes=None, short_test=False, character_id=None, auto_record=False, not_before=flow.FAR_FUTURE,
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
    out = []
    for item in contract()["documentos"].get(stage, []):
        text = docs.read(kit() / item["doc"], item["secciones"], item.get("excluir"))
        if text:
            out.append(text)
    return "\n\n".join(out)


def _base(rec: dict) -> str:
    return (f"Video de «{rec['topic']}». Detalles del pedido: {rec.get('description') or 'ninguno'}. "
            f"Hoy es {date.today().isoformat()}. Todo en espanol latinoamericano. Un video nuevo es solo datos: todo hecho, "
            "cifra, nombre, cargo y fecha sale de tu investigacion de la ventana pedida; los ejemplos de estilo no se reutilizan.")


def brief(rec: dict, stage: str, root=None) -> dict:
    if stage == "publicacion":
        return brief_publicacion(rec, root)
    c = contract()
    lim = c["limites"]
    base = _base(rec)
    if stage == "investigacion":
        return {"etapa": stage, "instrucciones": base + (
            " Investiga las noticias de la ventana con busqueda web y entrega un documento en Markdown estructurado como el ledger "
            "descrito abajo: las candidatas con su puntaje y las elegidas en orden, cada hecho con su cifra, fecha, fuentes y estado "
            "(confirmado, provisional o disputado), las personas con su cargo vigente verificado y los lugares con longitud y latitud. "
            "Entrega ademas la lista de fuentes con titulo, enlace y fecha de publicacion (no inventes ninguna).\n\n" + _docs("investigacion")),
            "limites": lim["investigacion"]}
    if stage == "guion":
        g = lim["guion"]
        return {"etapa": stage, "instrucciones": base + (
            " Redacta el guion del resumen como texto hablado, un segmento por noticia o parte de ella. Entrega para cada segmento solo "
            "su id y su texto: el tono, la intensidad y la voz los fija el diseno. La publicacion (titulos, miniaturas, descripcion y "
            "etiquetas) se entrega despues, en su propia etapa: no la escribas aqui.\n\n" + _docs("guion")),
            "limites": {"segmentos": g["segmentos"], "palabras_total": g["palabras"],
                        "palabras_por_segmento_max": g["palabras_por_segmento_max"]}}
    if stage == "medios":
        m = lim["medios"]
        return {"etapa": stage, "instrucciones": base + (
            " Busca las imagenes que necesita cada noticia y entrega la direccion directa de cada una (JPG, PNG o WEBP). Solo fuentes de uso "
            "libre o con licencia que permita publicarlas, indicando licencia y credito. Cada imagen lleva un id corto en minusculas y una "
            "descripcion de lo que muestra realmente (si es un retrato, de quien y con que cargo).\n\n" + _docs("medios")),
            "limites": {"imagenes_min": m["imagenes_min"], "imagenes_max": m["imagenes_max"], "peso_max_mb": 15,
                        "formatos": ["jpg", "png", "webp"], "id": "letras minusculas, numeros y guiones, 3 a 40"}}
    return {"etapa": stage, "instrucciones": base + (
        " Compón el plan visual del resumen: para cada segmento del guion elige las piezas del catalogo que muestran lo que dice, con sus "
        "campos, y la palabra de la voz (ancla) donde entran. Una pieza entra en un tiempo en segundos o en una palabra del texto del segmento "
        "escrita con @ delante (por ejemplo \"@democratas\", \"@250\", \"@democratas+0.4\"; si la palabra se repite, \"@palabra#2\" es la segunda "
        "vez). Si no pones `out`, la pieza sale cuando empieza el segmento siguiente. Declara los lugares con su longitud y latitud y las regiones "
        "propias como listas de paises o estados del mapa. Las imagenes se nombran por su id (campo `src`). El servidor arma la escena, la valida "
        "y te devuelve los errores y avisos con su ubicacion en el plan para que los corrijas.\n\n" + _docs("escenas")),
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
    "t": "entrada: segundos o ancla de voz (obligatorio)", "out": "salida: segundos o ancla; si se omite, cuando empieza el segmento siguiente",
    "dur": "duracion de la entrada (s)", "exit": "duracion de la salida (s)", "x/y": "posicion fija como fraccion del cuadro",
    "at": "lugar declarado en `lugares` o [longitud, latitud]; sustituye x,y", "dx/dy": "desplazamiento en pixeles de diseno",
    "scale/scalePortrait/scaleLandscape": "multiplicadores de tamano", "color": "nombre del tema (blue, red, yellow, green, orange, white) o hex",
    "font/weight/upper/tracking": "tipografia; por defecto hereda el tema",
}


def _components() -> list[dict]:
    return json.loads((kit() / contract()["catalogo"]).read_text(encoding="utf-8"))["components"]


def _by_type() -> dict[str, dict]:
    """tipo de pieza -> {target, resumen, params (union de las variantes), ejemplo}."""
    out: dict[str, dict] = {}
    for comp in _components():
        tipo = comp["params"].get("type", {}).get("default")
        if not tipo or tipo in EXCLUDED_TYPES:
            continue
        row = out.setdefault(tipo, {"target": comp["target"], "resumen": comp["summary"], "uso": comp.get("uso", ""),
                                    "params": {}, "ejemplo": comp.get("demo")})
        for key, spec in comp["params"].items():
            row["params"].setdefault(key, spec)
    return out


def catalog_view() -> list[dict]:
    """Lo que ve el asistente de cada pieza: para que sirve, campos propios y un ejemplo (sale del catalogo del motor)."""
    view = []
    for tipo, row in _by_type().items():
        fields = {}
        for key, spec in row["params"].items():
            if key in COMMON:
                continue
            default = spec.get("default")
            fields[key] = f"{spec.get('type')}" + (f" = {json.dumps(default, ensure_ascii=False)}" if default is not None else "") + \
                          f" · {spec.get('description', '')}"[:110]
        view.append({"tipo": tipo, "para_que": row["resumen"], "campos": fields,
                     "ejemplo": {k: v for k, v in (row["ejemplo"] or {}).items() if k != "type"} | {"tipo": tipo}})
    return view


def scene_context(root: Path, rec: dict) -> dict:
    ranges = _segment_ranges(root)
    return {"segmentos": [{"segmento": sid, "inicio_s": round(t0, 1), "fin_s": round(t1, 1)} for sid, t0, t1 in ranges],
            "duracion_s": round(_voice_end(root), 1),
            "imagenes_disponibles": sorted(p.stem for p in (root / "assets/media").glob("*.jpg"))}


# ── etapa 2: guion ───────────────────────────────────────────────────────────

def _run_check(root: Path, *, late: bool) -> tuple[list[str], list[str], dict | None]:
    """Ejecuta el validador del kit (tools/check.py): (errores, avisos, resumen)."""
    cmd = [sys.executable, str(kit() / "tools/check.py"), str(root)] + (["--tarde"] if late else [])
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
            errors.append({"campo": f"segmentos[{i}].id", "problema": "id invalido o repetido"})
        seen.add(sid)
        words = len(text.split())
        if words > lim["palabras_por_segmento_max"]:
            errors.append({"campo": f"segmentos[{i}].text",
                           "problema": f"{words} palabras; maximo {lim['palabras_por_segmento_max']} por segmento (parte la noticia en dos)"})
        rows.append({"id": sid, "tone": fixed["tono"], "intensity": fixed["intensidad"], "text": text})
    total = sum(len(r["text"].split()) for r in rows)
    low, high = lim["segmentos"]
    if not low <= len(rows) <= high:
        errors.append({"campo": "segmentos", "problema": f"{len(rows)} segmentos; entrega entre {low} y {high}"})
    low, high = lim["palabras"]
    if not low <= total <= high:
        errors.append({"campo": "segmentos", "problema": f"{total} palabras en total; deben ser entre {low} y {high}"})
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
                              f"La voz salio fuera de tolerancia (ritmo {wpm:.0f} palabras por minuto, error {wer:.2f}). "
                              "Ajusta el guion (frases mas cortas, nombres propios claros) y vuelve a entregarlo.")
        return
    _write_phase(root, "voice_ready", digest)
    duration = cc._audio_duration(root)
    low, high = vox["duracion_s"]
    if not low <= duration <= high:
        words = len(" ".join(s["text"] for s in json.loads((root / "assets/script.json").read_text())["segments"]).split())
        await _back_to_script(producer, production_id,
                              f"La narracion duro {duration:.0f} s con {words} palabras; debe durar entre {low} y {high} s. "
                              "Reescribe el guion con la extension adecuada.")
        return
    await command([sys.executable, tools / "transcribe.py", root / "assets/song.mp3", root / "assets/script.json",
                   root / "assets/lyrics.json"], log, timeout)
    if not (root / "assets/lyrics.json").exists():
        raise ValueError("sin transcripcion")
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


def _inicios_por_segmento(root: Path) -> dict[str, float]:
    """Inicio de cada segmento con el id que usa el asistente (s01, s02...) y con el id del guion."""
    out: dict[str, float] = {}
    for i, (sid, t0, _t1) in enumerate(_segment_ranges(root), start=1):
        out[f"s{i:02d}"] = t0
        out[sid] = t0
    return out


def _categoria_del_video(root: Path) -> str:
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


class _Plan:
    """Valida el plan del asistente contra el catalogo y lo convierte con la biblioteca del kit."""

    def __init__(self, root: Path, rec: dict):
        self.root, self.rec = root, rec
        self.errors: list[dict] = []
        self.types = _by_type()
        self.lib = _scene_lib()
        self.check = _check_module()
        self.words = _lyric_words(root)
        self.timer = self.check.make_timer(self.words)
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
    def _time(self, field: str, value, window: tuple[float, float] | None) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            self.err(field, "el tiempo es un numero de segundos o una ancla \"@palabra\"")
            return None
        resolved = self.timer(value)
        if resolved is None:
            self.err(field, f"la ancla {value!r} no es una palabra de la voz; usa una palabra de ese segmento")
            return None
        if window and not window[0] - _TOLERANCE_BEFORE <= resolved <= window[1] + _TOLERANCE_AFTER:
            self.err(field, f"entra en {resolved:.1f} s y el segmento dura {window[0]:.1f}-{window[1]:.1f} s; ancla en una palabra de este segmento")
            return None
        return resolved

    # -- partes
    def lugares(self, raw) -> None:
        if raw is None:
            return
        if not isinstance(raw, dict) or len(raw) > 80:
            return self.err("lugares", "objeto {nombre: [longitud, latitud]}, hasta 80")
        for name, coords in raw.items():
            ok = (isinstance(coords, list) and len(coords) == 2 and all(_is_number(v) for v in coords)
                  and -180 <= coords[0] <= 180 and -90 <= coords[1] <= 90)
            if not ok or not re.fullmatch(r"[^\x00-\x1f<>]{1,40}", str(name)):
                self.err(f"lugares.{name}", "usa [longitud, latitud] con valores validos y un nombre de hasta 40 caracteres")
            else:
                self.places[name] = coords

    def regiones(self, raw, scene) -> None:
        if raw is None:
            return
        if not isinstance(raw, dict) or len(raw) > 40:
            return self.err("regiones", "objeto {nombre: [ids de paises o estados]}, hasta 40")
        for name, ids in raw.items():
            if not isinstance(ids, list) or not ids or len(ids) > 120 or not all(isinstance(i, str) for i in ids):
                self.err(f"regiones.{name}", "lista de ids de paises (ISO2, por ejemplo ES) o estados (US-TX)")
                continue
            unknown = [i for i in ids if i not in self.geo_ids]
            if unknown:
                self.err(f"regiones.{name}", f"ids desconocidos en el mapa: {', '.join(unknown[:6])}")
                continue
            scene.region_union(name, ids)

    def piece(self, raw, field: str, window, next_start, scene, seg_i: int, p_i: int) -> None:
        if not isinstance(raw, dict):
            return self.err(field, "cada pieza es un objeto con `tipo`")
        tipo = raw.get("tipo")
        spec = self.types.get(tipo)
        if spec is None:
            return self.err(f"{field}.tipo", f"pieza desconocida {tipo!r}; usa un tipo del catalogo")
        params = {k: v for k, v in raw.items() if k != "tipo"}
        for key, value in params.items():
            declared = spec["params"].get(key)
            if declared is None or key == "type":
                self.err(f"{field}.{key}", f"campo no permitido en {tipo}")
            elif not _kind_ok(value, declared.get("type", "")):
                self.err(f"{field}.{key}", f"debe ser {declared.get('type')}")
        if "t" not in params:
            self.err(f"{field}.t", "obligatorio: segundos o ancla de la voz")
            return
        t = self._time(f"{field}.t", params["t"], window)
        out = params.get("out")
        if out is not None:
            self._time(f"{field}.out", out, None)
        elif next_start is not None:
            params["out"] = round(next_start, 2)
        if "src" in params and params["src"] is not None:
            if params["src"] not in self.media:
                self.err(f"{field}.src", f"imagen {params['src']!r} no entregada; usa uno de los ids de imagenes_disponibles")
            else:
                params["src"] = f"media/{params['src']}.jpg"
        for key in _PLACE_KEYS:
            value = params.get(key)
            if isinstance(value, str) and value not in self.places:
                self.err(f"{field}.{key}", f"lugar {value!r} sin declarar en `lugares`")
        if tipo == "highlight":
            region = params.get("region")
            if region is None or (region not in scene.regions and region not in self.geo_ids):
                self.err(f"{field}.region", f"region {region!r} desconocida; usa un id del mapa o una region declarada en `regiones`")
        if t is None or len(self.errors) >= _MAX_ERRORS:
            return
        start = params.pop("t")
        end = params.pop("out", None)
        if spec["target"] == "layers":
            if tipo == "highlight":
                scene.H(params.pop("region", None), params.pop("style", "blue"), start, end, params.pop("dur", 0.8),
                        params.pop("border", True))
                scene.hl[-1].update(params)
                self.prov["hl"].append((seg_i, p_i))
            elif tipo == "arc":
                scene.arco(params.pop("from", None), params.pop("to", None), start, end, **params)
                self.prov["arc"].append((seg_i, p_i))
            else:
                scene.capa(tipo, start, end, **params)
                self.prov["hl"].append((seg_i, p_i))
        else:
            scene.U(tipo, start, end, **params)
            self.prov["hud"].append((seg_i, p_i))

    def camera(self, raw, field: str, window, scene, seg_i: int, c_i: int, allowed: list[str]) -> None:
        if not isinstance(raw, dict):
            return self.err(field, "cada camara es un objeto con `t`")
        for key in raw:
            if key not in allowed:
                self.err(f"{field}.{key}", "campo de camara no permitido")
        for key in ("focus", "center"):
            value = raw.get(key)
            if isinstance(value, str) and value not in self.places and value not in self.geo_ids:
                self.err(f"{field}.{key}", f"lugar {value!r} sin declarar en `lugares`")
        if "t" not in raw or self._time(f"{field}.t", raw["t"], window) is None:
            return
        scene.cam(raw["t"], **{k: v for k, v in raw.items() if k != "t"})
        self.prov["camera"].append((seg_i, c_i))

    def build(self, plan: dict, fixed: dict, allowed_camera: list[str]):
        if not isinstance(plan, dict):
            raise StageError([{"campo": "escenas", "problema": "el plan es un objeto"}])
        for key in plan:
            if key not in {"lugares", "regiones", "cierre", "segmentos"}:
                self.err(key, "campo no permitido en el plan")
        scene = self.lib.Escena(self.root, fin_voz=_voice_end(self.root), cierre=fixed["cierre"], estilo=fixed["estilo"])
        self.lugares(plan.get("lugares"))
        scene.lugares(self.places)
        self.regiones(plan.get("regiones"), scene)
        close = plan.get("cierre") or {}
        if not isinstance(close, dict) or close.get("tipo", fixed["cierre"]) not in (1, 2) or set(close) - {"tipo", "lineas", "meta"}:
            self.err("cierre", "objeto {tipo: 1 o 2, lineas: [{text}], meta: texto}")
            close = {}
        scene.cierre = close.get("tipo", fixed["cierre"])
        segments = plan.get("segmentos")
        if not isinstance(segments, list):
            self.err("segmentos", "lista con un elemento por segmento del guion")
            segments = []
        wanted = [sid for sid, *_ in self.ranges]
        if [s.get("id") if isinstance(s, dict) else None for s in segments] != wanted:
            self.err("segmentos", f"un elemento por segmento del guion, en orden: {', '.join(wanted)}")
        starts = [t0 for _sid, t0, _t1 in self.ranges]
        for i, seg in enumerate(segments[:len(wanted)]):
            if not isinstance(seg, dict) or set(seg) - {"id", "camara", "piezas"}:
                self.err(f"segmentos[{i}]", "objeto con id, camara (lista) y piezas (lista)")
                continue
            window = (self.ranges[i][1], self.ranges[i][2])
            next_start = starts[i + 1] if i + 1 < len(starts) else None
            for j, cam in enumerate(seg.get("camara") or []):
                self.camera(cam, f"segmentos[{i}].camara[{j}]", window, scene, i, j, allowed_camera)
            for j, piece in enumerate(seg.get("piezas") or []):
                self.piece(piece, f"segmentos[{i}].piezas[{j}]", window, next_start, scene, i, j)
        if segments and not any(isinstance(s, dict) and s.get("camara") for s in segments[:1]):
            self.err("segmentos[0].camara", "falta la camara inicial (t: 0) del primer segmento")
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
    builder = _Plan(root, rec)
    scene, closing = builder.build(plan, c["fijo"], c["camara"])
    scene_path, config_path = root / "assets/scene.json", root / "assets/config.json"
    backup = {p: (root / p).read_bytes() if (root / p).exists() else None for p in ("assets/scene.json", "assets/config.json")}
    scene.escribir(titulo_cierre=closing["titulo_cierre"], meta_cierre=closing["meta_cierre"])
    try:
        errors, warnings, summary = _run_check(root, late=False)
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
        raise StageError([{"campo": "job", "problema": "la voz sigue en proceso"}], "ERR_WRONG_STAGE")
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


def _leer_json(path: Path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def brief_publicacion(rec: dict, root: Path | None) -> dict:
    """Etapa de publicación: reglas vigentes, componentes de miniatura, medios, segmentos y ejemplo."""
    if root is None:
        raise StageError([{"campo": "job", "problema": "falta la carpeta del video"}], "ERR_WRONG_STAGE")
    pub = contract()["publicacion"]
    guion = _leer_json(root / "assets/script.json", {}).get("segments", [])
    inicios = _inicios_por_segmento(root)
    segmentos = [{"segmento": f"s{i:02d}", "inicio_s": round(inicios.get(f"s{i:02d}", 0.0), 1), "texto": str(s.get("text", ""))[:140]}
                 for i, s in enumerate(guion, start=1)]
    contexto = publicacion.contexto(root, design_id=DESIGN, categoria=_categoria_del_video(root),
                                    ejemplo=pub["ejemplo"], segmentos=segmentos)
    return {"etapa": "publicacion", "instrucciones": _base(rec) + (
        " Escribe la publicacion del video: titulos, miniaturas, descripcion, etiquetas y comentario fijado. Usa solo las reglas y los "
        "medios de este contexto; toda cifra con digitos debe estar en el guion; sin emojis. Elige la miniatura (A, B o C) y completa "
        "los campos de cada una con su componente del contexto (`miniaturas`). Capitulos: un segmento de inicio por tema, el primero es "
        "s01; los tiempos los calcula el servidor. Las fuentes y los creditos los arma el servidor: no los escribas. "
        "No muestres ni guardes en archivos el contexto, el ejemplo ni el paquete: entregalo solo con la herramienta "
        "entregar_publicacion. Si esa herramienta no aparece en tu sesion, no la sustituyas con un archivo: dilo y para."),
        "limites": contexto}


async def deliver_publication(producer, rec, body: dict) -> dict:
    root = root_of(producer, rec)
    pub = contract()["publicacion"]
    manifest = _leer_json(root / "manifest.json", {})
    inicios = _inicios_por_segmento(root)
    return await publicacion.entregar(
        producer, rec, root, body, categoria=_categoria_del_video(root), design_id=DESIGN, inicios=inicios,
        duration=float(manifest.get("duration_seconds") or 0) or None,
        research=_leer_json(root / "research.json", {}).get("sources", []),
        licencias=_leer_json(root / "licencias.json", {}).get("medios", []))
