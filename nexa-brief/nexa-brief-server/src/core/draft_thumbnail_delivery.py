"""Profile card A and immutable per-delivery NodeMotion thumbnail snapshots."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from PIL import Image, ImageOps

from src.config.settings import settings
from src.config.profile_layout import layout_for_settings


def _card_root(template_id: str) -> Path:
    if not re.fullmatch(r"(?:promo|lyrics)-[a-z0-9-]+", template_id):
        raise ValueError("Plantilla NodeMotion inválida")
    return layout_for_settings(settings).cache_dir / "template-posters" / template_id


def card_path(template_id: str) -> Path | None:
    if not template_id.startswith(("promo-", "lyrics-")):
        return None
    root = _card_root(template_id)
    try:
        version = json.loads((root / "current.json").read_text())["version"]
        if not re.fullmatch(r"[a-f0-9]{20}", version):
            return None
        path = root / f"{version}.webp"
        return path if path.is_file() else None
    except (OSError, ValueError, KeyError):
        return None


def update_card(template_id: str, draft_id: str, manifest, jpg: Path) -> Path:
    """Convert the verified A JPEG; never capture the scene again or delete history."""
    from src.core.draft_thumbnails import _validate
    _validate(jpg, manifest.format)
    root = _card_root(template_id)
    root.mkdir(parents=True, exist_ok=True)
    version = manifest.option_fingerprints.get("A", manifest.fingerprint)
    target = root / f"{version}.webp"
    if not target.is_file():
        temporary = target.with_suffix(".pending.webp")
        with Image.open(jpg) as source:
            source.convert("RGB").save(temporary, "WEBP", quality=92)
        os.replace(temporary, target)
    pointer = root / "current.pending.json"
    pointer.write_text(json.dumps({"version": version, "option": "A", "draft_id": draft_id,
                                   "jpg": str(jpg), "jpg_sha256": hashlib.sha256(jpg.read_bytes()).hexdigest()}))
    os.replace(pointer, root / "current.json")
    return target


async def refresh_original_card(draft, job):
    from src.core import draft_thumbnails as thumbs
    manifest = thumbs.ThumbnailSet.model_validate(thumbs.preview_manifest(job, draft.details, draft.thumbnails.options))
    manifest.selected = draft.thumbnails.selected
    jpg = await thumbs.capture_selected(draft.draft_id, job, draft.details, "A", options=manifest.options)
    update_card(draft.template_id, draft.draft_id, manifest, jpg)
    manifest.urls = {o: f"/api/v1/drafts/{draft.draft_id}/thumbnails/{o}?v={manifest.option_fingerprints[o]}"
                     for o in ("A", "B") if thumbs.image_path(job, manifest, o).is_file()}
    return manifest


async def prepare_delivery(job_id: str, platform: str, output_format: str | None) -> dict | None:
    """Freeze the chosen option for this delivery; never run the video pipeline."""
    from src.core import drafts, draft_thumbnails as thumbs
    from src.core.data import collection, coordination
    row = collection("drafts").first({"job_id": job_id})
    if not row or not row.get("template_id", "").startswith(("lyrics-", "promo-")):
        return None
    async with coordination("draft-recording-" + row["draft_id"]):
        row = collection("drafts").get(row["draft_id"])
        draft = drafts.Draft.model_validate(row)
        job = drafts.load_job(draft.draft_id)
        if job is None or draft.details is None or draft.thumbnails is None:
            raise ValueError("El video no tiene una selección de miniatura disponible")
        manifest = thumbs.ThumbnailSet.model_validate(thumbs.preview_manifest(job, draft.details, draft.thumbnails.options))
        option = draft.thumbnails.selected
        jpg = await thumbs.capture_selected(draft.draft_id, job, draft.details, option, options=manifest.options)
        thumbs._validate(jpg, manifest.format)
        if draft.original and option == "A":
            update_card(draft.template_id, draft.draft_id, manifest, jpg)
        sent = platform in {"instagram", "facebook"} or (platform == "youtube" and output_format != "9x16")
        cover = jpg
        if platform in {"instagram", "facebook"} and output_format == "9x16":
            cover = jpg.with_name(jpg.stem + "-9x16.jpg")
            if not cover.is_file():
                temporary = cover.with_suffix(".pending.jpg")
                with Image.open(jpg) as image:
                    ImageOps.pad(image.convert("RGB"), (720, 1280), color="#101010").save(temporary, "JPEG", quality=92)
                os.replace(temporary, cover)
        return {"draft_id": draft.draft_id, "option": option,
                "version": manifest.option_fingerprints[option], "path": str(cover),
                "sha256": hashlib.sha256(cover.read_bytes()).hexdigest(), "sent": sent,
                "capability": "uploaded_image" if sent else "video_frame"}
