"""Trabajos editoriales de imagen preparados por un agente externo."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src.adapters.data.section_store import Section
from src.core.image_posts.designs import ImageDesign
from src.core.image_posts.plan import build_image_plan, plan_hash
from src.core.image_posts.security import redact_persisted_value
from src.core.image_posts.strategies.base import numbers_in
from src.core.image_posts.validate import validate_plan
from src.core.image_posts.models import (
    EditorialRecord, EditorialReview, EditorialSlide, NetworkCopy, PostCopy, PostStatus,
    PublicationRecord, SourceReference, TechnicalRecord,
)


class ImageJobError(ValueError):
    def __init__(self, code: str, message: str = "", fields: list[dict] | None = None):
        self.code = code
        self.fields = fields or []
        super().__init__(message or code)


class StrictPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResearchFact(StrictPayload):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    text: str = Field(min_length=10, max_length=2000)
    source_name: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=10, max_length=2048)
    locator: str = Field(min_length=1, max_length=500)
    published_at: str | None = Field(default=None, max_length=80)
    event_date: str | None = Field(default=None, max_length=80)

    @field_validator("url")
    @classmethod
    def public_https_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("La fuente requiere una URL HTTPS pública")
        return value


class ResearchPayload(StrictPayload):
    facts: list[ResearchFact] = Field(min_length=1, max_length=20)

    @field_validator("facts")
    @classmethod
    def distinct_facts(cls, facts: list[ResearchFact]) -> list[ResearchFact]:
        if len({fact.id for fact in facts}) != len(facts):
            raise ValueError("Los identificadores de hechos deben ser únicos")
        return facts


class CopyPayload(StrictPayload):
    headline: str = Field(min_length=1, max_length=55)
    body: str = Field(min_length=1, max_length=115)
    stat: str | None = Field(
        default=None, max_length=8,
        description="Cifra breve de hasta 8 caracteres; explica las unidades largas en el titular o cuerpo.",
    )
    fact_ids: list[str] = Field(min_length=1, max_length=20)


class MediaPayload(StrictPayload):
    # La primera versión admite láminas tipográficas; no acepta medios sin licencia.
    assets: list[dict] = Field(default_factory=list, max_length=0)


class SlidesPayload(StrictPayload):
    layout: Literal["hero", "hero_text"]


class PublicationPayload(StrictPayload):
    title: str = Field(min_length=1, max_length=120)
    facebook_caption: str = Field(min_length=1, max_length=2200)
    instagram_caption: str = Field(min_length=1, max_length=2200)
    alt_text: str = Field(min_length=1, max_length=1000)
    hashtags: list[str] = Field(default_factory=list, max_length=20)
    fact_ids: list[str] = Field(min_length=1, max_length=20)


STAGE_MODELS = {
    "research": ResearchPayload,
    "copy": CopyPayload,
    "media": MediaPayload,
    "slides": SlidesPayload,
    "publication": PublicationPayload,
}


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def design_fingerprint(design: ImageDesign, post_type: str = "image") -> str:
    content = {"manifest": design.manifest, "skill": design.skill(), "flow_version": design.flow.version,
               "stages": [{"id": stage.id, "depends_on": list(stage.depends_on),
                           "instructions": design.stage_prompt(stage.id)}
                          for stage in design.flow.stages]}
    if post_type == "carousel":
        from src.core.image_posts.carousel_jobs import MODELS, prompt
        content["carousel_prompts"] = {stage: prompt(design.root, stage) for stage in MODELS}
    return _digest(content)


def stage_model(job: dict, stage: str):
    if job.get("post_type", "image") == "carousel":
        from src.core.image_posts.carousel_jobs import MODELS
        return MODELS.get(stage) or STAGE_MODELS.get(stage)
    return STAGE_MODELS.get(stage)


def stage_instruction(job: dict, design: ImageDesign, stage: str) -> str:
    if job.get("post_type", "image") == "carousel" and stage != "research":
        from src.core.image_posts.carousel_jobs import prompt
        return prompt(design.root, stage)
    return design.stage_prompt(stage)


def _validate_references(stage: str, payload: dict, outputs: dict, post_type: str = "image") -> None:
    if stage not in {"copy", "publication"}:
        return
    facts = {fact["id"]: fact for fact in outputs["research"]["facts"]}
    if post_type == "carousel" and stage == "copy":
        for slide in payload["slides"]:
            ids = slide["fact_ids"]
            if len(ids) != len(set(ids)) or any(fact_id not in facts for fact_id in ids):
                raise ImageJobError("ERR_INVALID_INPUT", "Cada lámina debe citar hechos de la investigación")
            supported = set().union(*(numbers_in(facts[fact_id]["text"]) for fact_id in ids))
            if any(numbers_in(slide[field]) - supported for field in ("headline", "body")):
                raise ImageJobError("ERR_INVALID_INPUT", "La lámina contiene cifras sin respaldo")
        return
    fact_ids = payload["fact_ids"]
    if len(fact_ids) != len(set(fact_ids)) or any(fact_id not in facts for fact_id in fact_ids):
        raise ImageJobError("ERR_INVALID_INPUT", "Los hechos citados deben existir en la investigación")
    used = (set().union(*(set(slide["fact_ids"]) for slide in outputs["copy"]["slides"]))
            if post_type == "carousel" and stage == "publication" else
            set(outputs["copy"]["fact_ids"]) if stage == "publication" else set())
    if stage == "publication" and used != set(fact_ids):
        raise ImageJobError("ERR_INVALID_INPUT", "La publicación debe citar los hechos de la lámina")
    supported = set().union(*(numbers_in(facts[fact_id]["text"]) for fact_id in fact_ids))
    fields = ("headline", "body", "stat") if stage == "copy" else (
        "title", "facebook_caption", "instagram_caption", "alt_text",
    )
    for field in fields:
        if numbers_in(payload.get(field) or "") - supported:
            raise ImageJobError("ERR_INVALID_INPUT", f"{field} contiene cifras sin respaldo en los hechos citados")
    if post_type == "carousel" and stage == "publication":
        for text, slide in zip(payload["alt_texts"], outputs["copy"]["slides"]):
            slide_supported = set().union(*(numbers_in(facts[ident]["text"]) for ident in slide["fact_ids"]))
            if numbers_in(text) - slide_supported:
                raise ImageJobError("ERR_INVALID_INPUT", "El texto alternativo contiene cifras sin respaldo en su lámina")


class ImageAgentJobs:
    def __init__(self, data_dir: Path | None = None):
        self.section = Section("image-agent-jobs", data_dir)

    @staticmethod
    def _jobs(section: dict) -> dict:
        return section["documents"].setdefault("jobs", {})

    async def create(self, design: ImageDesign, topic: str, image_format: str, key: str,
                     post_type: Literal["image", "carousel"] = "image") -> dict:
        if not re.fullmatch(r"[0-9a-f]{48}", key):
            raise ImageJobError("ERR_INVALID_INPUT", "Se requiere una clave de idempotencia válida")
        topic = topic.strip()
        if not 5 <= len(topic) <= 200 or image_format not in design.manifest["formats"] or post_type not in {"image", "carousel"}:
            raise ImageJobError("ERR_INVALID_INPUT", "Tópico o formato inválido")
        request = redact_persisted_value({
            "design_id": design.manifest["id"], "category_id": design.manifest["category"],
            "style_id": design.manifest["style_id"], "design_fingerprint": design_fingerprint(design, post_type),
            "topic": topic, "format": image_format,
        })
        if post_type == "carousel":
            request["post_type"] = post_type
        digest = _digest(request)
        now = _now()

        def tx(section):
            jobs = self._jobs(section)
            ledger = section["documents"].setdefault("creation_keys", {})
            previous = ledger.get(key)
            if previous:
                if previous["digest"] != digest:
                    raise ImageJobError("ERR_INVALID_INPUT", "Clave reutilizada con otro contenido")
                return jobs[previous["job_id"]]
            job_id = "ijob_" + uuid.uuid4().hex
            job = {"job_id": job_id, **request, "created_at": now, "updated_at": now,
                   "revision": 1, "outputs": {}, "publication_id": None}
            jobs[job_id] = job
            ledger[key] = {"digest": digest, "job_id": job_id}
            return job

        return await self.section.mutate_async(tx)

    def get(self, job_id: str) -> dict | None:
        if not re.fullmatch(r"ijob_[a-f0-9]{32}", job_id):
            return None
        return self._jobs(self.section.read()).get(job_id)

    def list(self, categories: set[str] | None = None) -> list[dict]:
        return [
            job for job in self._jobs(self.section.read()).values()
            if categories is None or job["category_id"] in categories
        ]

    async def delete_for_publications(
        self, publication_ids: set[str], job_ids: set[str] | None = None,
    ) -> int:
        """Remove image-agent stage data and its creation-key receipts for purged posts."""
        targets = set(job_ids or ())
        publication_ids = set(publication_ids)

        def tx(section):
            jobs = self._jobs(section)
            removed = {
                job_id for job_id, job in jobs.items()
                if job_id in targets or job.get("publication_id") in publication_ids
            }
            for job_id in removed:
                jobs.pop(job_id, None)
            ledger = section["documents"].setdefault("creation_keys", {})
            for key, entry in list(ledger.items()):
                if isinstance(entry, dict) and entry.get("job_id") in removed:
                    ledger.pop(key, None)
            return len(removed)

        return await self.section.mutate_async(tx)

    def creation_status(self, key: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{48}", key):
            raise ImageJobError("ERR_INVALID_INPUT")
        ledger = self.section.read()["documents"].get("creation_keys", {})
        return "ready" if key in ledger else "not_found"

    async def submit(self, design: ImageDesign, job_id: str, stage: str, raw: dict,
                     image_cache=None) -> dict:
        current = self.get(job_id)
        if not current or current["design_id"] != design.manifest["id"]:
            raise ImageJobError("ERR_NOT_FOUND")
        post_type = current.get("post_type", "image")
        model = stage_model(current, stage)
        if model is None:
            raise ImageJobError("ERR_NOT_FOUND", "Etapa desconocida")
        try:
            payload = redact_persisted_value(model.model_validate(raw).model_dump(mode="json"))
        except ValidationError as exc:
            fields = [{"campo": ".".join(map(str, error["loc"])), "problema": error["msg"]}
                      for error in exc.errors(include_input=False, include_url=False)]
            raise ImageJobError("ERR_INVALID_INPUT", fields=fields) from exc

        if post_type == "carousel" and stage == "media":
            previous = current["outputs"].get(stage)
            if previous:
                if previous.get("request") == payload:
                    return current
                raise ImageJobError("ERR_WRONG_STAGE", "La etapa ya fue entregada con otros datos")
            next_stage = design.flow.next_stage(set(current["outputs"]))
            if not next_stage or next_stage.id != stage:
                raise ImageJobError("ERR_WRONG_STAGE", "Completa primero la etapa pendiente")
            if current["design_fingerprint"] != design_fingerprint(design, post_type):
                raise ImageJobError("ERR_NEEDS_REVIEW")
            if image_cache is None:
                raise ImageJobError("ERR_NEEDS_REVIEW", "La caché de medios no está disponible")
            from src.core.image_posts.media_sources import find_images, normalize_license_url
            from src.core.image_posts.image_licensing import accepted_license
            assets = []
            for query in payload["queries"]:
                found = await find_images(query, image_cache, n=4)
                if not found:
                    raise ImageJobError("ERR_INVALID_INPUT", "No se encontró una foto con licencia para " + query)
                for image in found:
                    if not (accepted_license(image.license) and image.author and image.source_url and image.license_url):
                        continue
                    attribution = image.attribution or f"{image.author} · {image.license} · {image.source_url}"
                    assets.append({"asset_id": "img_" + image.sha256[:12], "sha256": image.sha256,
                                   "license_id": image.license, "license_url": normalize_license_url(image.license_url) or None,
                                   "author": image.author or "Autor desconocido", "url": image.source_url,
                                   "title": image.title, "attribution": attribution,
                                   "width": image.width, "height": image.height})
            if payload["queries"] and not assets:
                raise ImageJobError("ERR_INVALID_INPUT", "Las fotos encontradas no tienen créditos completos")
            payload = {"request": payload, "assets": assets}

        def tx(section):
            job = self._jobs(section).get(job_id)
            if not job or job["design_id"] != design.manifest["id"]:
                raise ImageJobError("ERR_NOT_FOUND")
            if job["design_fingerprint"] != design_fingerprint(design, post_type):
                raise ImageJobError("ERR_NEEDS_REVIEW", "El diseño cambió desde la creación del trabajo")
            outputs = job["outputs"]
            if stage in outputs:
                if outputs[stage] == payload:
                    return job
                raise ImageJobError("ERR_WRONG_STAGE", "La etapa ya fue entregada con otros datos")
            next_stage = design.flow.next_stage(set(outputs))
            if next_stage is None or next_stage.id != stage:
                raise ImageJobError("ERR_WRONG_STAGE", "Completa primero la etapa pendiente")
            _validate_references(stage, payload, outputs, post_type)
            if stage == "slides" and post_type == "carousel":
                available = len(outputs["media"]["assets"])
                layouts = payload["slides"]
                has_photo = any(item["media_index"] is not None for item in layouts)
                if payload["visual_style"] == "fotografico" and not has_photo:
                    raise ImageJobError("ERR_INVALID_INPUT", "El carrusel requiere al menos una foto")
                if payload["visual_style"] == "fotografico" and (any(item["media_index"] is None for item in layouts[:-1]) or layouts[-1]["media_index"] is not None):
                    raise ImageJobError("ERR_INVALID_INPUT", "Las primeras cuatro láminas requieren foto y la última es tipográfica")
                if payload["visual_style"] == "tipografico" and has_photo:
                    raise ImageJobError("ERR_INVALID_INPUT", "El diseño tipográfico no admite fotos")
                if any((item["layout"] == "hero_text") != (item["media_index"] is None)
                       or item["media_index"] is not None and item["media_index"] >= available for item in layouts):
                    raise ImageJobError("ERR_INVALID_INPUT", "Cada foto debe corresponder a un medio encontrado")
            if stage == "slides" and post_type == "image" and (payload["layout"] == "hero") != bool(outputs["copy"]["stat"]):
                raise ImageJobError("ERR_INVALID_INPUT", "El layout hero requiere una cifra y hero_text no la usa")
            outputs[stage] = payload
            job["revision"] += 1
            job["updated_at"] = _now()
            return job

        return await self.section.mutate_async(tx)

    async def build_publication(self, job_id: str, service) -> PublicationRecord:
        job = self.get(job_id)
        if not job:
            raise ImageJobError("ERR_NOT_FOUND")
        if set(job["outputs"]) != set(STAGE_MODELS):
            raise ImageJobError("ERR_WRONG_STAGE", "Faltan etapas editoriales")
        outputs = job["outputs"]
        if job.get("post_type", "image") == "carousel":
            from src.core.image_posts.carousel_jobs import build_publication
            return await self._persist_publication(job_id, service, build_publication(job, service), outputs)
        facts = {fact["id"]: fact for fact in outputs["research"]["facts"]}
        copy = outputs["copy"]
        publication = outputs["publication"]
        style = service._style(job["category_id"], job["style_id"])
        claims = [{"id": fact_id, "source_id": "source_" + fact_id,
                   "locator": facts[fact_id]["locator"], "url": facts[fact_id]["url"]}
                  for fact_id in copy["fact_ids"]]
        texts = [{"role": "kicker", "value": "TECNOLOGÍA", "claim_refs": []}]
        for role, value in (("stat", copy["stat"]), ("headline", copy["headline"]),
                            ("body", copy["body"]), ("source", facts[copy["fact_ids"][0]]["source_name"])):
            if value:
                texts.append({"role": role, "value": value, "claim_refs": copy["fact_ids"]})
        handle = (style.brand or {}).get("handle")
        if handle:
            texts.append({"role": "handle", "value": handle, "claim_refs": []})
        slide = {"slide_id": "slide_01", "order": 1,
                 "layout": "cifra_que_frena:" + outputs["slides"]["layout"],
                 "elements": [], "texts": texts, "media": [], "claim_refs": claims}
        plan = build_image_plan(category_id=job["category_id"], source_video_id=None,
                                source_kind="topic", source_id=job_id,
                                source_revision=_digest(outputs["research"]), template_id="daily_fact",
                                slides=[slide], style=style, format=job["format"],
                                seed=int(job_id[-8:], 16))
        validate_plan(plan, style, media_bytes={}).require()
        plan_data = plan.to_dict()
        plan_data["plan_hash"] = plan_hash(plan, style)
        stamp = datetime.fromisoformat(job["created_at"].replace("Z", "+00:00"))
        suffix = job_id.removeprefix("ijob_")
        sources = [SourceReference(source_id="source_" + claim_id, claim_ids=[claim_id],
                                   title=facts[claim_id]["source_name"], url=facts[claim_id]["url"],
                                   locator=facts[claim_id]["locator"])
                   for claim_id in copy["fact_ids"]]
        captions = {
            "facebook": NetworkCopy(caption=publication["facebook_caption"], caption_claim_refs=publication["fact_ids"]),
            "instagram": NetworkCopy(caption=publication["instagram_caption"], caption_claim_refs=publication["fact_ids"]),
            "hashtags": publication["hashtags"],
        }
        record = PublicationRecord(
            publication_id="pub_" + suffix, post_id="img_" + suffix, revision=1, record_version=1,
            created_at=stamp, updated_at=stamp, status=PostStatus.DRAFT,
            technical=TechnicalRecord(kind="image", template_id="daily_fact", composition_plan=plan_data,
                                      copy_sources={claim_id: "agente" for claim_id in copy["fact_ids"]}),
            editorial=EditorialRecord(category_id=job["category_id"], strategy_id="cifra_que_frena",
                                      source_video_id=None, source_kind="topic", source_id=job_id,
                                      topic=job["topic"], title=publication["title"], sources=sources,
                                      hashtags=publication["hashtags"],
                                      slides=[EditorialSlide(slide_id="slide_01", alt_text_fb=publication["alt_text"],
                                                             alt_text_ig=publication["alt_text"],
                                                             claim_refs=copy["fact_ids"])],
                                      copy=PostCopy(**captions), review=EditorialReview(required=True)),
        )
        return await self._persist_publication(job_id, service, record, outputs)

    async def _persist_publication(self, job_id: str, service, record: PublicationRecord, outputs: dict) -> PublicationRecord:
        saved = await service.repository.create(record, f"image-agent:{job_id}",
                                                idempotency_request_hash=_digest(outputs))
        if record.technical.kind == "carousel":
            from src.core.image_posts.resources_document import write_resources_document
            write_resources_document(service, saved)

        def attach(section):
            current = self._jobs(section)[job_id]
            if current["publication_id"] not in (None, saved.publication_id):
                raise ImageJobError("ERR_NEEDS_REVIEW")
            current["publication_id"] = saved.publication_id
            current["updated_at"] = _now()
        await self.section.mutate_async(attach)
        return saved
