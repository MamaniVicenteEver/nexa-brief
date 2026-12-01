"""Validate and prepare the Atlas in Motion scene plan."""

from __future__ import annotations

import asyncio
import difflib
import math
import re
import subprocess
import sys
import unicodedata
from src.config.settings import settings
from src.core.agente.designs import docs
from . import catalog as atlas_catalog
from src.core.agente.flow import StageError
from src.core.agente.flow import clean
from src.core.agente.flow import root_of
from .config import DESIGN, _read_json, _write_json, REVIEW_FORMATS
from .runtime import _service
from .script import _ID


_ANCHOR = re.compile(r"^([\wÁÉÍÓÚÑÜáéíóúñü]+)(?:#([1-9]\d*))?(?:([+-]\d+(?:\.\d+)?))?$", re.UNICODE)


_NON_TEXT = {"statement.title", "statement.jump", "text.year", "year.big", "header.date", "caption.transcript", "caption.words"}


_PLAN_KEYS = {"lugares", "segmentos"}


_SEGMENT_PLAN_KEYS = {"id", "plan"}


_PLAN_FIELDS = {"camara", "texto", "componentes", "medios"}


_TEXT_FIELDS = {"fecha", "lugar", "titular", "nota", "year", "salto"}


_CAMERA_FIELDS = {"center", "zoom", "bearing", "pitch", "offset"}


_ITEM_FIELDS = {"tipo", "ancla", "desfase_s", "duracion_s", "hasta", "parametros"}


def _style_context(service, rec: dict) -> dict:
    style_id = rec.get("estilo")
    try:
        style = service.style(DESIGN, style_id, atlas_catalog.FORMAT)
    except Exception as exc:
        raise StageError([{"campo": "estilo", "problema": "the requested style is no longer available"}]) from exc
    if rec.get("style_revision") and style.get("revision") != rec["style_revision"]:
        raise StageError([{"campo": "estilo", "problema": "the style revision changed; select the style again"}])
    tokens = style.get("tokens") or {}
    return {
        "id": style["id"],
        "nombre": style.get("name", style["id"]),
        "idea": style.get("idea", ""),
        "revision": style["revision"],
        "formato": atlas_catalog.FORMAT,
        "colores": tokens.get("colores", {}),
        "fuentes": tokens.get("fuentes", {}),
    }


def _catalog_context(service, rec: dict, format: str = atlas_catalog.FORMAT) -> dict:
    catalog = atlas_catalog.catalog_for_style(service, rec.get("estilo"), format)
    if rec.get("style_revision") and catalog["estilo_revision"] != rec["style_revision"]:
        raise StageError([{"campo": "estilo", "problema": "the style revision changed; select the style again"}])
    return catalog


def _normal_word(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value.casefold())
    return re.sub(r"[^a-z0-9]", "", normalized.encode("ascii", "ignore").decode("ascii"))


def _timed_ranges(root: Path) -> list[dict]:
    """Align spoken words to script segments using the same matching strategy as the scene builder."""
    script = _read_json(root / "assets/script.json", {})
    lyrics = _read_json(root / "assets/lyrics.json", {})
    segments = script.get("segments", []) if isinstance(script, dict) else []
    lyric_segments = lyrics.get("segments", []) if isinstance(lyrics, dict) else []
    words = [word for segment in lyric_segments if isinstance(segment, dict)
             for word in segment.get("words", []) if isinstance(word, dict)]
    if not isinstance(segments, list) or not words:
        return []

    script_tokens = []
    spans = []
    for segment in segments:
        text = str(segment.get("text", "")) if isinstance(segment, dict) else ""
        tokens = re.findall(r"\S+", text)
        start = len(script_tokens)
        script_tokens.extend(_normal_word(token) for token in tokens)
        spans.append((segment, start, len(script_tokens)))
    spoken_tokens = [_normal_word(str(word.get("word", ""))) for word in words]
    aligned = {}
    for block in difflib.SequenceMatcher(None, script_tokens, spoken_tokens, autojunk=False).get_matching_blocks():
        for index in range(block.size):
            aligned[block.a + index] = block.b + index

    def nearest(index: int, step: int) -> int:
        while 0 <= index < len(script_tokens) and index not in aligned:
            index += step
        if index in aligned:
            return aligned[index]
        return 0 if step > 0 else len(words) - 1

    result = []
    for segment, start_idx, end_idx in spans:
        if end_idx <= start_idx:
            continue
        first, last = nearest(start_idx, 1), nearest(end_idx - 1, -1)
        if last < first:
            first, last = last, first
        spoken = words[first:last + 1]
        try:
            start_s = float(spoken[0].get("start", 0))
            end_s = float(spoken[-1].get("end", spoken[-1].get("start", start_s)))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(start_s) or not math.isfinite(end_s) or end_s < start_s:
            continue
        result.append({
            "id": segment.get("id", ""), "start": start_s, "end": end_s,
            "text": str(segment.get("text", "")),
            "transcript": " ".join(str(word.get("word", "")).strip() for word in spoken),
            "words": spoken,
        })
    return result


def _ranges(root: Path) -> list[tuple[str, float, float, str, str]]:
    return [(row["id"], row["start"], row["end"], row["text"], row["transcript"])
            for row in _timed_ranges(root)]


def _voice_end(root: Path) -> float:
    lyrics = _read_json(root / "assets/lyrics.json", {})
    meta = lyrics.get("metadata", {}) if isinstance(lyrics, dict) else {}
    try:
        return float(meta.get("duration") or lyrics["segments"][-1]["end"] + 2)
    except (ValueError, TypeError, KeyError, IndexError):
        return 0.0


def _media_files(root: Path) -> dict[str, str]:
    media = root / "assets/media"
    result = {}
    for path in sorted(media.glob("*")) if media.is_dir() else []:
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            result[path.stem] = path.relative_to(root).as_posix()
    return result


def scene_context(root: Path, rec: dict) -> dict:
    rows = _ranges(root)
    service = _service()
    style = _style_context(service, rec)
    catalog = _catalog_context(service, rec)
    return {
        "segmentos": [{"segmento": row[0], "inicio_s": round(row[1], 1), "fin_s": round(row[2], 1),
                       "texto_guion": row[3], "transcripcion": row[4]} for row in rows],
        "duracion_s": round(_voice_end(root), 1),
        "imagenes_disponibles": sorted(_media_files(root)),
        "estilo": style,
        "tipos_disponibles": [piece["tipo"] for piece in catalog["piezas"]],
    }


def _anchor_word(anchor: str) -> tuple[str, int, float]:
    match = _ANCHOR.fullmatch(anchor)
    word = _normal_word(match.group(1))
    occurrence = int(match.group(2) or 1)
    shift = float(match.group(3) or 0)
    return word, occurrence, shift


def _anchor_seconds(anchor: str, segment: dict) -> float:
    word, occurrence, shift = _anchor_word(anchor)
    low, high = segment["start"] - 0.05, segment["end"] + 0.05
    hits = [float(row.get("start", 0)) for row in segment.get("words", [])
            if low <= float(row.get("start", 0)) <= high and _normal_word(str(row.get("word", ""))) == word]
    if len(hits) < occurrence:
        raise StageError([{"campo": "ancla", "problema": "the anchor must appear in the segment voice transcript"}])
    return hits[occurrence - 1] + shift


def _validate_anchor(anchor, segment: dict, field: str) -> str:
    if not isinstance(anchor, str) or not _ANCHOR.fullmatch(anchor):
        raise StageError([{"campo": field, "problema": "use a word from the segment; use #2 to indicate repetition"}])
    word, occurrence, _shift = _anchor_word(anchor)
    low, high = segment["start"] - 0.05, segment["end"] + 0.05
    hits = [row for row in segment.get("words", [])
            if low <= float(row.get("start", 0)) <= high and _normal_word(str(row.get("word", ""))) == word]
    if len(hits) < occurrence:
        raise StageError([{"campo": field, "problema": "the anchor must appear in the segment voice transcript"}])
    return anchor


def _validate_camera(camera, field: str) -> dict:
    if not isinstance(camera, dict) or set(camera) - _CAMERA_FIELDS:
        raise StageError([{"campo": field, "problema": "the camera contains unsupported fields"}])
    result = dict(camera)
    if "center" in result:
        center = result["center"]
        if (not isinstance(center, list) or len(center) != 2
                or any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in center)
                or not -180 <= center[0] <= 180 or not -90 <= center[1] <= 90):
            raise StageError([{"campo": f"{field}.center", "problema": "use valid longitude and latitude"}])
    for key, low, high in (("zoom", 1, 15), ("bearing", -360, 360), ("pitch", 0, 85)):
        value = result.get(key)
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high):
            raise StageError([{"campo": f"{field}.{key}", "problema": "value is outside the camera range"}])
    offset = result.get("offset")
    if offset is not None and (isinstance(offset, bool) or not isinstance(offset, (int, float))
                               or not math.isfinite(offset) or not -5 <= offset <= 60):
        raise StageError([{"campo": f"{field}.offset", "problema": "use an offset between -5 and 60 seconds"}])
    return result


def _validate_text(text: dict, field: str) -> dict:
    if not isinstance(text, dict) or set(text) - _TEXT_FIELDS:
        raise StageError([{"campo": field, "problema": "the text block contains unsupported fields"}])
    out = {}
    for key, value in text.items():
        if not isinstance(value, str):
            raise StageError([{"campo": f"{field}.{key}", "problema": "text must be a string"}])
        out[key] = clean(value, f"{field}.{key}", max_len=180)
    return out


def _validate_item(item: dict, components: dict, media_files: dict, places: dict, script_segment: dict,
                   spoken_segment: dict, field: str) -> dict:
    if not isinstance(item, dict) or set(item) - _ITEM_FIELDS:
        raise StageError([{"campo": field, "problema": "the component contains unsupported fields"}])
    name = item.get("tipo")
    piece = components.get(name)
    if piece is None:
        raise StageError([{"campo": f"{field}.tipo", "problema": "component is not available in the style catalog"}])
    params = atlas_catalog.validate_params(
        piece, item.get("parametros", {}), f"{field}.parametros", media_files, places
    )
    out = {"tipo": name, **params}
    if item.get("ancla") is not None:
        out["ancla"] = _validate_anchor(item["ancla"], spoken_segment, f"{field}.ancla")
    if item.get("desfase_s") is not None:
        value = item["desfase_s"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not -5 <= value <= 60:
            raise StageError([{"campo": f"{field}.desfase_s", "problema": "use an offset between -5 and 60 seconds"}])
        out["offset"] = value
    duration = item.get("duracion_s")
    until = item.get("hasta")
    if duration is not None and until is not None:
        raise StageError([{"campo": field, "problema": "choose duration or an end segment, not both"}])
    if duration is not None:
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0.8 <= duration <= 120:
            raise StageError([{"campo": f"{field}.duracion_s", "problema": "use a duration between 0.8 and 120 seconds"}])
        out["dur"] = duration
    if until is not None:
        if not isinstance(until, str) or until != "fin" and not _ID.fullmatch(until):
            raise StageError([{"campo": f"{field}.hasta", "problema": "use another segment ID or the literal `fin`"}])
        out["hasta"] = until
    return out


def _validate_scene_plan(root: Path, rec: dict, scene_in: dict, script: dict, catalog: dict) -> tuple[dict, dict]:
    if not isinstance(scene_in, dict) or set(scene_in) - _PLAN_KEYS:
        raise StageError([{"campo": "plan", "problema": "the plan contains unsupported fields"}])
    source_segments = script.get("segments")
    received = scene_in.get("segmentos")
    if not isinstance(source_segments, list) or not source_segments or not isinstance(received, list):
        raise StageError([{"campo": "segmentos", "problema": "the plan needs one row per script segment"}])
    if len(received) != len(source_segments):
        raise StageError([{"campo": "segmentos", "problema": "preserve all script segments"}])
    expected_ids = [row.get("id") for row in source_segments]
    if [row.get("id") if isinstance(row, dict) else None for row in received] != expected_ids:
        raise StageError([{"campo": "segmentos", "problema": "preserve script IDs and order"}])
    if any(not _ID.fullmatch(str(ident)) for ident in expected_ids):
        raise StageError([{"campo": "guion", "problema": "segments need consecutive sNN IDs"}])

    components = atlas_catalog.component_map(catalog)
    media_files = _media_files(root)
    places_in = scene_in.get("lugares", {})
    if not isinstance(places_in, dict) or len(places_in) > 100:
        raise StageError([{"campo": "lugares", "problema": "declare up to 100 places"}])
    places = {}
    for name, coords in places_in.items():
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            raise StageError([{"campo": "lugares", "problema": "each place needs a short name"}])
        if (not isinstance(coords, list) or len(coords) != 2
                or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in coords)
                or not -180 <= coords[0] <= 180 or not -90 <= coords[1] <= 90):
            raise StageError([{"campo": f"lugares.{name}", "problema": "use valid longitude and latitude"}])
        places[clean(name, "lugares", max_len=100)] = coords

    out_segments = []
    max_end = _voice_end(root)
    spoken_by_id = {row["id"]: row for row in _timed_ranges(root)}
    if max_end <= 0 or not spoken_by_id:
        raise StageError([{"campo": "transcripcion", "problema": "there are no valid voice timings to anchor the plan"}])
    starts = {ident: spoken_by_id[ident]["start"] for ident in expected_ids if ident in spoken_by_id}
    ends = {ident: spoken_by_id[ident]["end"] + 0.4 for ident in expected_ids if ident in spoken_by_id}
    if len(starts) != len(expected_ids):
        raise StageError([{"campo": "transcripcion", "problema": "voice timings do not cover all segments"}])
    for index, (received_row, source_row) in enumerate(zip(received, source_segments)):
        field = f"segmentos[{index}]"
        if not isinstance(received_row, dict) or set(received_row) != _SEGMENT_PLAN_KEYS:
            raise StageError([{"campo": field, "problema": "each row contains only id and plan"}])
        plan = received_row.get("plan")
        if not isinstance(plan, dict) or set(plan) - _PLAN_FIELDS:
            raise StageError([{"campo": f"{field}.plan", "problema": "invalid segment plan"}])
        if "camara" not in plan:
            raise StageError([{"campo": f"{field}.plan.camara", "problema": "declare the segment camera"}])
        camera = _validate_camera(plan["camara"], f"{field}.plan.camara")
        camera_at = starts[source_row["id"]] + float(camera.get("offset", 0))
        if camera_at < 0 or camera_at > max_end - 1:
            raise StageError([{"campo": f"{field}.plan.camara.offset", "problema": "the camera falls outside the voice duration"}])
        text = _validate_text(plan.get("texto", {}), f"{field}.plan.texto")
        components_in = plan.get("componentes", [])
        media_in = plan.get("medios", [])
        if not isinstance(components_in, list) or not isinstance(media_in, list) or len(components_in) + len(media_in) > 32:
            raise StageError([{"campo": f"{field}.plan", "problema": "submit up to 32 components per segment"}])
        spoken = spoken_by_id[source_row["id"]]
        pieces = [_validate_item(row, components, media_files, places, source_row, spoken, f"{field}.plan.componentes[{i}]")
                  for i, row in enumerate(components_in)]
        pieces += [_validate_item(row, components, media_files, places, source_row, spoken, f"{field}.plan.medios[{i}]")
                   for i, row in enumerate(media_in)]
        if not pieces:
            raise StageError([{"campo": field, "problema": "each segment needs visual support from the catalog"}])
        if all(row["tipo"] in _NON_TEXT or row["tipo"].startswith(("statement.", "text.", "year.", "header.", "caption.")) for row in pieces):
            raise StageError([{"campo": field, "problema": "each segment needs at least one non-text visual component"}])
        for row in pieces:
            if row.get("hasta") and row["hasta"] != "fin" and row["hasta"] not in expected_ids:
                raise StageError([{"campo": f"{field}.plan", "problema": "the end segment does not exist in the script"}])
            if row.get("hasta") and row["hasta"] != "fin" and expected_ids.index(row["hasta"]) < index:
                raise StageError([{"campo": f"{field}.plan", "problema": "the end segment must be the current one or a later one"}])
            anchor = row.get("ancla")
            start_at = _anchor_seconds(anchor, spoken) if anchor else starts[source_row["id"]]
            start_at += float(row.get("offset", 0))
            if start_at < 0 or start_at > max_end - 1:
                raise StageError([{"campo": f"{field}.plan", "problema": "the component falls outside the voice duration"}])
            if "dur" in row:
                end_at = min(start_at + float(row["dur"]), max_end - 1)
                end_at = max(end_at, start_at + 0.8)
            else:
                until = row.get("hasta")
                end_at = (max_end - 9 if until == "fin" else ends.get(until, ends[source_row["id"]]))
                end_at = max(end_at, start_at + 0.8)
            if end_at > max_end + 0.01:
                raise StageError([{"campo": f"{field}.plan", "problema": "the component exceeds the available voice duration"}])
        out_segments.append({
            "id": source_row["id"],
            "plan": {"camara": camera, "texto": text, "componentes": pieces, "medios": []},
        })
    output = {"lugares": places, "segmentos": out_segments}
    # The universal builder expects each segment plan inside script.json.
    out_script = dict(script)
    out_script["escena"] = dict(script.get("escena") or {})
    out_script["escena"].update(estilo=rec["estilo"], places=places)
    plan_by_id = {row["id"]: row["plan"] for row in out_segments}
    out_script["segments"] = [dict(row, plan=plan_by_id[row["id"]]) for row in source_segments]
    return output, out_script


def _run_scene_builder(root: Path) -> tuple[int, str]:
    builder = settings.templates_dir / "nodeatlas/atlas-en-movimiento/tools/build_scene.py"
    result = subprocess.run([sys.executable, str(builder), str(root)], capture_output=True, text=True, timeout=180, check=False)
    return result.returncode, (result.stdout + "\n" + result.stderr).strip()


def _run_native_validation(scene: Path) -> tuple[int, str]:
    validator = settings.templates_dir / "nodeatlas/atlas-en-movimiento/engine/tactico/tools/validate.mjs"
    result = subprocess.run(["node", str(validator), str(scene)], capture_output=True, text=True, timeout=120, check=False)
    return result.returncode, (result.stdout + "\n" + result.stderr).strip()


def _run_coverage_audit(root: Path, *, lightweight: bool) -> tuple[int, str]:
    audit = settings.templates_dir / "nodeatlas/atlas-en-movimiento/tools/cobertura-audit.mjs"
    args = ["node", str(audit), str(root)]
    if lightweight:
        args.append("--ligero")
    result = subprocess.run(args, capture_output=True, text=True, timeout=120, check=False)
    return result.returncode, (result.stdout + "\n" + result.stderr).strip()


def _public_audit_error(message: str) -> str:
    clean_lines = []
    for line in message.splitlines():
        if not docs.INTERNAL.search(line):
            clean_lines.append(line)
    return re.sub(r"\s+", " ", " ".join(clean_lines)).strip()[:280] or "visual coverage does not meet the design minimum"


async def deliver_scene(producer, rec: dict, scene_in: dict) -> dict:
    if rec.get("agente_audio") != "ready":
        raise StageError([{"campo": "job", "problema": "voice preparation is still running"}], "ERR_WRONG_STAGE")
    root = root_of(producer, rec)
    service = _service()
    catalog9 = _catalog_context(service, rec, "9x16")
    catalog16 = _catalog_context(service, rec, "16x9")
    visible9 = {row["tipo"] for row in catalog9["piezas"]}
    visible16 = {row["tipo"] for row in catalog16["piezas"]}
    # Una pieza debe existir en ambos formatos que admite el flujo de revisión.
    common_types = visible9 & visible16
    catalog9["piezas"] = [row for row in catalog9["piezas"] if row["tipo"] in common_types]
    script_path, scene_path, config_path = (root / "assets/script.json", root / "assets/scene.json", root / "assets/config.json")
    script = _read_json(script_path, {})
    _, updated_script = _validate_scene_plan(root, rec, scene_in, script, catalog9)
    backup = {path: path.read_bytes() if path.exists() else None for path in (script_path, scene_path, config_path)}
    try:
        _write_json(script_path, updated_script)
        code, output = await asyncio.to_thread(_run_scene_builder, root)
        if code or not scene_path.is_file():
            raise StageError([{"campo": "escenas", "problema": _public_audit_error(output)}])
        scene = _read_json(scene_path, {})
        if scene.get("estilo") != rec.get("estilo") or not isinstance(scene.get("items"), list):
            raise StageError([{"campo": "escenas", "problema": "the generator did not preserve the style or components"}])
        from src.core.showcase.prepare import prepare_scene
        config = _read_json(config_path, {})
        prepared = {format: prepare_scene(service, DESIGN, estilo=rec["estilo"], scene=scene, config=config, format=format)
                    for format in REVIEW_FORMATS}
        prepared16, prepared9 = prepared["16x9"], prepared["9x16"]
        if prepared16["style_revision"] != prepared9["style_revision"]:
            raise StageError([{"campo": "estilo", "problema": "the style revision does not match across formats"}])
        scene = prepared16["scene"]
        scene["estiloRevision"] = prepared16["style_revision"]
        config = prepared16["config"]
        _write_json(scene_path, scene)
        _write_json(config_path, config)
        from src.core.explainer import native_production as native
        native.validate_atlas_episode_runtime(root)
        code, output = await asyncio.to_thread(_run_native_validation, scene_path)
        if code:
            raise StageError([{"campo": "escenas", "problema": _public_audit_error(output)}])
        code, output = await asyncio.to_thread(_run_coverage_audit, root, lightweight=bool(rec.get("short_test")))
        if code:
            raise StageError([{"campo": "escenas", "problema": _public_audit_error(output)}])
        duration = float(scene.get("duration") or scene.get("end") or 0)
        if not math.isfinite(duration) or duration <= 0:
            raise StageError([{"campo": "escenas", "problema": "the scene duration is invalid"}])
        from src.core.explainer.producer import _script_hash, _write_phase
        _write_phase(root, "scene_ready", _script_hash(root))
        from src.core.agente.flow import start_post
        started = await start_post(producer, rec, root, duration=duration)
        return {**started, "duracion_s": round(duration, 1), "piezas": len(scene.get("items", [])), "cobertura": "validada"}
    except Exception:
        for path, data in backup.items():
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
        raise


def progress(root: Path) -> list[dict]:
    scene = _read_json(root / "assets/scene.json", {})
    items = scene.get("items", []) if isinstance(scene, dict) else []
    return [{"n": index + 1, "segundo": item.get("t"), "pieza": item.get("type"),
             "titulo": item.get("text") or item.get("label") or ""}
            for index, item in enumerate(items) if isinstance(item, dict) and item.get("type") not in _NON_TEXT]
