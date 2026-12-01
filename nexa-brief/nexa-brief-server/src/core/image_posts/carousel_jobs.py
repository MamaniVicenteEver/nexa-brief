"""Contrato editorial de un carrusel creado por un agente externo."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CarouselSlideCopy(StrictPayload):
    headline: str = Field(min_length=1, max_length=55)
    body: str = Field(min_length=1, max_length=115)
    fact_ids: list[str] = Field(min_length=1, max_length=20)


class CarouselCopyPayload(StrictPayload):
    slides: list[CarouselSlideCopy] = Field(min_length=5, max_length=5)


class CarouselMediaPayload(StrictPayload):
    queries: list[str] = Field(default_factory=list, max_length=1, description="Una búsqueda para el diseño fotográfico; lista vacía para el tipográfico.")

    @field_validator("queries")
    @classmethod
    def validate_queries(cls, values: list[str]) -> list[str]:
        if any(not 3 <= len(value.strip()) <= 120 or "://" in value for value in values):
            raise ValueError("Cada búsqueda debe tener entre 3 y 120 caracteres y no puede ser una URL")
        return [value.strip() for value in values]


class CarouselSlideLayout(StrictPayload):
    layout: Literal["hero_text", "photo_top", "photo_full", "photo_side"]
    media_index: int | None = Field(default=None, ge=0, le=3)


class CarouselSlidesPayload(StrictPayload):
    visual_style: Literal["fotografico", "tipografico"] = Field(default="fotografico", description="Fotográfico: apariencia de referencia Amarillista. Tipográfico: sin fotografías.")
    slides: list[CarouselSlideLayout] = Field(min_length=5, max_length=5)


class CarouselPublicationPayload(StrictPayload):
    title: str = Field(min_length=1, max_length=120)
    facebook_caption: str = Field(min_length=1, max_length=2200)
    instagram_caption: str = Field(min_length=1, max_length=2200)
    alt_texts: list[str] = Field(min_length=5, max_length=5)
    hashtags: list[str] = Field(default_factory=list, max_length=20)
    fact_ids: list[str] = Field(min_length=1, max_length=20)

    @field_validator("alt_texts")
    @classmethod
    def validate_alt_texts(cls, values: list[str]) -> list[str]:
        if any(not 1 <= len(value.strip()) <= 1000 for value in values):
            raise ValueError("Cada lámina necesita un texto alternativo de hasta 1000 caracteres")
        return [value.strip() for value in values]


MODELS = {
    "copy": CarouselCopyPayload,
    "media": CarouselMediaPayload,
    "slides": CarouselSlidesPayload,
    "publication": CarouselPublicationPayload,
}


def prompt(design_root: Path, stage: str) -> str:
    path = design_root / "agent-flow" / "prompts" / "carousel" / f"{stage}.md"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Faltan instrucciones de carrusel")
    value = path.read_text(encoding="utf-8").strip()
    if not value or len(value) > 30_000:
        raise ValueError("Las instrucciones de carrusel son inválidas")
    return value


def supported(design_root: Path) -> bool:
    try:
        for stage in MODELS:
            prompt(design_root, stage)
        return True
    except (OSError, ValueError):
        return False


def build_publication(job: dict, service):
    """Construye un registro de cinco láminas usando hechos y fotos verificables."""
    from datetime import datetime

    from src.core.image_posts.agent_jobs import _digest
    from src.core.image_posts.image_licensing import accepted_license
    from src.core.image_posts.models import (
        EditorialRecord, EditorialReview, EditorialSlide, NetworkCopy, PostCopy,
        PostStatus, PublicationRecord, SourceReference, TechnicalRecord,
    )
    from src.core.image_posts.plan import build_image_plan, plan_hash
    from src.core.image_posts.validate import validate_plan

    outputs = job["outputs"]
    facts = {fact["id"]: fact for fact in outputs["research"]["facts"]}
    copies = outputs["copy"]["slides"]
    layouts = outputs["slides"]["slides"]
    visual_style = outputs["slides"].get("visual_style", "legacy")
    media = outputs["media"]["assets"]
    publication = outputs["publication"]
    style = service._style(job["category_id"], job["style_id"])
    used_ids = list(dict.fromkeys(fact for slide in copies for fact in slide["fact_ids"]))
    media_bytes = {}
    slides = []
    for index, (copy, layout) in enumerate(zip(copies, layouts), 1):
        ids = copy["fact_ids"]
        claims = [{"id": ident, "source_id": "source_" + ident,
                   "locator": facts[ident]["locator"], "url": facts[ident]["url"]} for ident in ids]
        source = ", ".join(dict.fromkeys(facts[ident]["source_name"] for ident in ids))
        if re.search(r"https?://|www\.", source + " " + copy["headline"] + " " + copy["body"], re.I):
            raise ValueError("La lámina no puede mostrar URL; usa el nombre de la fuente")
        texts = [{"role": "kicker", "value": "TECNOLOGÍA", "claim_refs": []},
                 {"role": "headline", "value": copy["headline"], "claim_refs": ids},
                 {"role": "body", "value": copy["body"], "claim_refs": ids},
                 {"role": "source", "value": "Fuente: " + source, "claim_refs": ids}]
        handle = (style.brand or {}).get("handle")
        if handle:
            texts.append({"role": "handle", "value": handle, "claim_refs": []})
        elements, references = [], []
        media_index = layout["media_index"]
        if media_index is not None:
            photo = media[media_index]
            if re.search(r"https?://|www\.", photo["author"], re.I):
                raise ValueError("El crédito visible necesita un nombre de autor, no una URL")
            if not accepted_license(photo["license_id"]):
                raise ValueError("La foto no tiene una licencia admitida")
            content = service.image_cache.get_by_sha256(photo["sha256"])
            if content is None:
                raise ValueError("No se encontró la foto verificada en la caché")
            media_bytes[photo["asset_id"]] = content
            references = [{key: photo[key] for key in
                           ("asset_id", "sha256", "license_id", "license_url", "author", "url")}]
            references[0]["changes"] = "Recorte y ajuste de contraste"
            elements = [{"type": "photo", "asset_id": photo["asset_id"], "value": photo["title"]}]
            credit = f"Imagen: {photo['author']} · {photo['license_id']}"
            texts.append({"role": "credit", "value": credit, "claim_refs": []})
        visual_layout = ("rough_fotografico:am_alto_photo" if visual_style == "fotografico" and media_index is not None
                         else "hilo_guardable:" + layout["layout"])
        slides.append({"slide_id": f"slide_{index:02}", "order": index,
                       "layout": visual_layout, "elements": elements,
                       "texts": texts, "media": references, "claim_refs": claims})
    plan = build_image_plan(category_id=job["category_id"], source_video_id=None,
                            source_kind="topic", source_id=job["job_id"],
                            source_revision=_digest(outputs["research"]), template_id="five_slides",
                            slides=slides, style=style, format=job["format"],
                            seed=int(job["job_id"][-8:], 16))
    validate_plan(plan, style, media_bytes=media_bytes).require()
    plan_data = plan.to_dict()
    plan_data["plan_hash"] = plan_hash(plan, style)
    stamp = datetime.fromisoformat(job["created_at"].replace("Z", "+00:00"))
    suffix = job["job_id"].removeprefix("ijob_")
    sources = [SourceReference(source_id="source_" + ident, claim_ids=[ident],
                               title=facts[ident]["source_name"], url=facts[ident]["url"],
                               locator=facts[ident]["locator"]) for ident in used_ids]
    credits = list(dict.fromkeys(
        f"{item['author']} · {item['license_id']} · {item['license_url']} · {item['url']} · Cambios: Recorte y ajuste de contraste"
        for layout in layouts if (idx := layout['media_index']) is not None for item in [media[idx]]
    ))
    comment = "Créditos visuales: " + " | ".join(credits) if credits else None
    captions = PostCopy(
        facebook=NetworkCopy(caption=publication["facebook_caption"], caption_claim_refs=publication["fact_ids"], first_comment=comment),
        instagram=NetworkCopy(caption=publication["instagram_caption"], caption_claim_refs=publication["fact_ids"], first_comment=comment),
        hashtags=publication["hashtags"],
    )
    return PublicationRecord(
        publication_id="pub_" + suffix, post_id="img_" + suffix, revision=1, record_version=1,
        created_at=stamp, updated_at=stamp, status=PostStatus.DRAFT,
        technical=TechnicalRecord(kind="carousel", template_id="five_slides", composition_plan=plan_data,
                                  copy_sources={ident: "agente" for ident in used_ids}),
        editorial=EditorialRecord(category_id=job["category_id"], strategy_id="hilo_guardable",
                                  source_video_id=None, source_kind="topic", source_id=job["job_id"],
                                  topic=job["topic"], title=publication["title"], sources=sources,
                                  hashtags=publication["hashtags"],
                                  slides=[EditorialSlide(slide_id=slide["slide_id"],
                                                         alt_text_fb=publication["alt_texts"][i],
                                                         alt_text_ig=publication["alt_texts"][i],
                                                         claim_refs=copies[i]["fact_ids"])
                                          for i, slide in enumerate(slides)],
                                  copy=captions, review=EditorialReview(required=True)),
    )
