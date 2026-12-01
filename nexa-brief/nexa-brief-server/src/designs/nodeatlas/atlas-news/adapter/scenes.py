"""News scene validation and assembly."""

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
from src.core.agente import catalog, flow, publication
from src.core.agente.designs import docs
from src.core.agente.flow import StageError, clean, root_of
from src.core.explainer import cara_a_cara_production as cc

from .config import _MAX_ERRORS, _PLACE_KEYS, _TOLERANCE_BEFORE, _TOLERANCE_AFTER, _check_module, _scene_lib, contract, kit
from .catalog import _by_type
from .timing import _lyric_words, _voice_end, _segment_ranges, _segment_word_groups, _is_number, _kind_ok
from .script import _public, _restore, _run_check

def scene_context(root: Path, rec: dict) -> dict:
    ranges = _segment_ranges(root)
    return {"segmentos": [{"segmento": sid, "inicio_s": round(t0, 1), "fin_s": round(t1, 1)} for sid, t0, t1 in ranges],
            "duracion_s": round(_voice_end(root), 1),
            "imagenes_disponibles": sorted(p.stem for p in (root / "assets/media").glob("*.jpg"))}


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
