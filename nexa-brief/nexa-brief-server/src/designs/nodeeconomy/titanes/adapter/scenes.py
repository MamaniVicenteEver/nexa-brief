"""Adapt validated TITANES input to the shared scene checker and post-production."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import re
import subprocess
import sys
from functools import lru_cache

from src.core.agente import flow
from src.core.agente.designs import docs, rough, rough_catalog
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer.catalog import KIT_DIR
from src.core.explainer.producer import _script_hash, _write_phase

from .config import DESIGN

scene_context = rough.scene_context
progress = rough.progress

_MEDIA_ID = re.compile(r"[a-z0-9][a-z0-9-]{2,39}")
_OPENINGS = {"titanes.introv1", "titanes.introv2", "common.tabloid"}
_TEXT_FIELDS = {
    "muestra": "shows",
    "busqueda": "query",
    "revision_medio": "media_review",
    "relacion": "domain_reason",
}


@lru_cache(maxsize=1)
def layer_tools():
    spec = importlib.util.spec_from_file_location("titanes_capas", KIT_DIR / "tools/capas.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def layer_catalog():
    catalog = layer_tools().load_catalog()
    entries = {item["id"]: item for item in catalog["assets"]}
    listing = layer_tools().compact_list(catalog)
    for item in listing:
        item["licencia"] = entries[item["id"]]["source"]["license"]
    return listing


def public_components():
    pieces = rough_catalog.public_catalog(DESIGN)
    photo = next(piece for piece in pieces if piece["tipo"] == "titanes.foto")
    photo["parametros"]["src"].update(type="media", descripcion="ID de una imagen o un clip entregado")
    photo["ejemplo"]["src"] = "id-de-imagen"
    from .config import package

    entries = json.loads((package().root / "showcase/catalog.json").read_text(encoding="utf-8"))["entries"]
    capas = next(entry for entry in entries if entry.get("id") == "common.capas")
    pieces.append({
        "tipo": capas["id"],
        "descripcion": capas["summary"],
        "parametros": {key: {field: value for field, value in spec.items()
                            if field in {"type", "required", "options", "min", "max"}}
                       for key, spec in capas["params"].items()},
        "ejemplo": {"elenco": [{"id": "personaje", "asset": "ejecutivo", "pose": "de-pie"}]},
        "especifica": False,
        "requisitos_especificos": {},
    })
    return pieces


def error(field, message):
    return StageError([{"campo": field, "problema": message}])


def media_source(root, value, media_type, field):
    if not isinstance(value, str) or not _MEDIA_ID.fullmatch(value):
        raise error(field, "use an ID from submitted media")
    extensions = (".jpg",) if media_type == "imagen" else (".mp4",) if media_type == "video" else (".jpg", ".mp4")
    matches = [value + extension for extension in extensions
               if (root / "assets/media" / (value + extension)).is_file()]
    if len(matches) != 1:
        raise error(field, "select one submitted media ID and specify its type if ambiguous")
    return f"assets/media/{matches[0]}"


def number(value, field, *, minimum=0, maximum=None):
    if type(value) not in (int, float) or not math.isfinite(value) or value < minimum:
        raise error(field, "invalid number")
    if maximum is not None and value > maximum:
        raise error(field, "value exceeds the limit")
    return value


@lru_cache(maxsize=1)
def dramatic_scenes():
    contract = KIT_DIR / "designs/titanes/dramatic-scenes.json"
    data = json.loads(contract.read_text(encoding="utf-8"))
    return {f"titanes.{item['id']}": (data["params"], item) for item in data["scenes"]}


def validate_dramatic_scene(component, params, field):
    common, scene = dramatic_scenes()[component]
    for key, rule in {**common, **scene["params"]}.items():
        if rule["type"] == "string" and rule.get("required") and not params.get(key, "").strip():
            raise error(f"{field}.{key}", "use a concrete value for this scene")
        if rule["type"] == "color" and key in params and not re.fullmatch(r"#[0-9a-fA-F]{6}", params[key]):
            raise error(f"{field}.{key}", "use a color in #RRGGBB format")

    if "set" not in params and not params.get("cast"):
        return
    approved = {item["id"]: item for item in layer_tools().load_catalog()["assets"] if item["status"] == "aprobado"}
    if (location := params.get("set")) and approved.get(location, {}).get("type") != "fondo":
        raise error(f"{field}.set", "use an approved background ID")
    for role, pick in params.get("cast", {}).items():
        if role not in scene["actors"] or not isinstance(pick, dict) or pick.keys() - {"asset", "pose"}:
            raise error(f"{field}.cast", "use a listed role with asset and optional pose")
        ident = pick.get("asset")
        actor = approved.get(ident, {}) if isinstance(ident, str) else {}
        if actor.get("type") not in {"personaje", "mano", "grupo"}:
            raise error(f"{field}.cast.{role}.asset", "use an approved character ID")
        pose = pick.get("pose", actor["default_pose"])
        if not isinstance(pose, str) or pose not in actor["poses"]:
            raise error(f"{field}.cast.{role}.pose", "use a pose available for this character")
        lo, hi = actor["limits"]["scale"]
        slot = scene["actors"][role]
        if any(not lo <= slot[orientation][2] <= hi for orientation in ("wide", "portrait")):
            raise error(f"{field}.cast.{role}.asset", "choose a character compatible with the scene scale")

def shot(root, item, field):
    allowed = {"tipo", "segundo", "ancla", "duracion", "hasta", "capa", "parametros", *_TEXT_FIELDS}
    if not isinstance(item, dict) or item.keys() - allowed:
        raise error(field, "shot or field not allowed")
    component = item.get("tipo")
    params = item.get("parametros", {})
    if not isinstance(component, str) or not isinstance(params, dict):
        raise error(field, "component and parameters are required")
    beat = {"use": component}
    if ("segundo" in item) == ("ancla" in item):
        raise error(field, "provide exactly one second or anchor")
    if "segundo" in item:
        beat["t"] = number(item["segundo"], f"{field}.segundo")
    else:
        beat["at"] = clean(item["ancla"], f"{field}.ancla", max_len=200)
        if not beat["at"]:
            raise error(f"{field}.ancla", "anchor is required")
    if "duracion" in item:
        if "hasta" in item:
            raise error(field, "provide duration or until")
        beat["dur"] = number(item["duracion"], f"{field}.duracion", minimum=0.001, maximum=120)
    if "hasta" in item:
        beat["until"] = clean(item["hasta"], f"{field}.hasta", max_len=200)
    if "capa" in item:
        if item["capa"] not in ("main", "overlay", "bg"):
            raise error(f"{field}.capa", "invalid layer")
        beat["layer"] = item["capa"]
    for public, stored in _TEXT_FIELDS.items():
        if public in item:
            beat[stored] = clean(item[public], f"{field}.{public}", max_len=500)

    if component == "common.capas":
        # The shared layer schema restricts every asset to registered IDs and
        # checks poses, anchors, animation bounds and upload-free configuration.
        beat["params"] = params
    elif component == "titanes.foto" and "src" in params:
        other = {key: value for key, value in params.items() if key != "src"}
        beat["params"] = rough_catalog.validate_params(root, component, other, f"{field}.parametros", design=DESIGN)
        beat["params"]["src"] = media_source(root, params["src"], params.get("tipo"), f"{field}.parametros.src")
    else:
        beat["params"] = rough_catalog.validate_params(root, component, params, f"{field}.parametros", design=DESIGN)
        if component in dramatic_scenes():
            validate_dramatic_scene(component, beat["params"], f"{field}.parametros")
    return beat


def assemble(root, record, plan):
    if not isinstance(plan, dict) or set(plan) != {"planos"}:
        raise error("escenas", "submit a list of shots")
    rows = plan["planos"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1000:
        raise error("planos", "invalid count")
    beats = [shot(root, item, f"planos[{index}]") for index, item in enumerate(rows)]
    if beats[0].get("t") != 0 or beats[0]["use"] not in _OPENINGS:
        raise error("planos[0]", "the opening starts at zero with an introduction component")
    result = {"version": 1, "family": DESIGN, "title": record["topic"], "defaults": {"offset": -0.12}, "beats": beats}
    problems = layer_tools().scene_check(result)
    if problems:
        raise StageError([{"campo": "escenas", "problema": message[:250]} for message in problems[:30]])
    return result


async def deliver_scene(producer, record, scene):
    if record.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "voice preparation is still running"}], "ERR_WRONG_STAGE")
    root = root_of(producer, record)
    storyboard = root / "assets/storyboard.json"
    manifest = root / "manifest.json"
    backup = {path: path.read_bytes() if path.exists() else None for path in (storyboard, manifest)}
    result = assemble(root, record, scene)
    try:
        storyboard.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        check = await asyncio.to_thread(
            subprocess.run, [sys.executable, str(KIT_DIR / "tools/check_storyboard.py"), str(root)],
            capture_output=True, text=True, timeout=180, check=False,
        )
        if check.returncode:
            errors = [line.split("✗", 1)[1].strip()[:250] for line in check.stdout.splitlines() if "✗" in line]
            raise StageError([{"campo": "escenas", "problema": message} for message in errors[:30]
                              if not docs.INTERNAL.search(message)] or
                             [{"campo": "escenas", "problema": "could not validate the composition"}])
        lyrics = json.loads((root / "assets/lyrics.json").read_text(encoding="utf-8"))
        duration = float(lyrics.get("metadata", {}).get("duration") or 0)
        if not math.isfinite(duration) or duration <= 0:
            raise error("escenas", "duration is not available")
    except Exception:
        for path, contents in backup.items():
            if contents is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(contents)
        raise
    _write_phase(root, "scene_ready", _script_hash(root))
    started = await flow.start_post(producer, record, root, duration=duration)
    return {**started, "planos": len(result["beats"]), "duracion_s": round(duration, 1)}


async def prepare_review(page):
    await page.wait_for_function("() => !!window.__promo?.seek", timeout=180_000)
    await page.evaluate("""async () => {
        await document.fonts.ready;
        if (window.__tabloidFontReady) await window.__tabloidFontReady;
        await window.__promo.seek(Number(new URLSearchParams(location.search).get("t") || 0));
    }""")
