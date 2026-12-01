"""Scene schema and delivery."""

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

def scene_context(root: Path, rec: dict) -> dict:
    return {"transcripcion": flow.transcript_hint(root), "duracion_s": round(cc._audio_duration(root), 1),
            "imagenes_disponibles": sorted(p.stem for p in (root / "assets/media").glob("*.jpg"))}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class _Subject(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,29}$")
    title: str = Field(alias="titulo", min_length=1, max_length=60)
    media_id: str = Field(alias="medio", pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")
    fit: Literal["cover", "contain"] = "cover"


class _Shot(_Strict):
    time: float | str = Field(alias="t")
    mode: Literal["duo", "single"] = Field(alias="modo")
    focus: Literal["left", "right", "both"] = "both"
    headline: str = Field(alias="titular", min_length=1, max_length=80)
    pose: str = Field("talk", max_length=30)
    subjects: list[str] = Field(alias="sujetos", default_factory=list, max_length=2)


class _Support(_Strict):
    subject: str = Field(alias="sujeto", pattern=r"^[a-z][a-z0-9_-]{0,29}$")
    media_id: str = Field(alias="medio", pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")
    at: float | str
    duration: float = Field(alias="dur", gt=0, le=30)


class _Scenes(_Strict):
    subjects: list[_Subject] = Field(alias="sujetos", min_length=2, max_length=12)
    shots: list[_Shot] = Field(alias="planos", min_length=12, max_length=80)
    supporting_media: list[_Support] = Field(alias="apoyos", default_factory=list, max_length=60)

_Sujeto, _Plano, _Apoyo, _Escenas = _Subject, _Shot, _Support, _Scenes

def _shape(scene_in: dict) -> dict:
    try:
        return _Scenes.model_validate(scene_in).model_dump(by_alias=True)
    except ValidationError as exc:
        raise StageError([{"campo": ".".join(str(p) for p in e["loc"]) or "escenas", "problema": e["msg"][:160]}
                          for e in exc.errors()[:20]]) from None


def _scene_files(root: Path, rec: dict, scene_in: dict) -> tuple[dict, dict]:
    poses = set(cc.visual_contract(rec["character_id"])["poses"])
    duration = cc._audio_duration(root)
    errors = []

    def media(mid: str, field: str) -> str:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", str(mid)) or not (root / f"assets/media/{mid}.jpg").is_file():
            errors.append({"campo": field, "problema": f"image '{mid}' was not submitted"})
        return f"assets/media/{mid}.jpg"

    subjects = []
    for i, s in enumerate(scene_in.get("sujetos", [])):
        sid = s.get("id", "")
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,29}", sid):
            errors.append({"campo": f"sujetos[{i}].id", "problema": "invalid format"})
        subjects.append({"id": sid, "title": clean(s.get("titulo", ""), f"sujetos[{i}].titulo", max_len=60),
                         "src": media(s.get("medio", ""), f"sujetos[{i}].medio"),
                         "fit": s.get("fit", "cover") if s.get("fit") in {"cover", "contain"} else "cover"})
    ids = {s["id"] for s in subjects}
    shots = []
    for i, p in enumerate(scene_in.get("planos", [])):
        if p.get("pose", "talk") not in poses:
            errors.append({"campo": f"planos[{i}].pose", "problema": f"use one of {sorted(poses)}"})
        ref = [x for x in p.get("sujetos", [])]
        if any(x not in ids for x in ref):
            errors.append({"campo": f"planos[{i}].sujetos", "problema": "undefined subject"})
        shots.append({"t": p.get("t"), "mode": p.get("modo"), "focus": p.get("focus", "both"),
                      "headline": clean(p.get("titular", ""), f"planos[{i}].titular", max_len=80),
                      "pose": p.get("pose", "talk"), "character": rec["character_id"],
                      "subjects": [{"id": x} for x in ref]})
    overlays = []
    for i, a in enumerate(scene_in.get("apoyos", [])):
        if a.get("sujeto") not in ids:
            errors.append({"campo": f"apoyos[{i}].sujeto", "problema": "undefined subject"})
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
        raise StageError([{"campo": "job", "problema": "voice preparation is still running"}], "ERR_WRONG_STAGE")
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
