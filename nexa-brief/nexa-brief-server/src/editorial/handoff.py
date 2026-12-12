"""A Studio operator can hand off one video and an edition scope to an authenticated MCP agent."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from src.core.explainer.runtime import named_lock
from src.editorial import edition_scope

router = APIRouter()


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[a-zA-Z0-9_-]{32}$")
    actor: str = Field(min_length=1, max_length=200)


class Delivery(Claim):
    source_revision: str = Field(min_length=1, max_length=100)
    source_hash: str = Field(min_length=1, max_length=128)
    output: dict


def _key(code: str) -> str:
    return hashlib.sha256(code.encode("ascii")).hexdigest()


async def issue(video_id: str, actor: str, check: dict) -> dict:
    from src.editorial.requests import requests

    code = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(hours=2)
    await requests().insert({
        "id": _key(code), "kind": "handoff", "state": "offered", "actor": actor,
        "video_id": video_id, "locale": check["locale"], "source_revision": check["source_revision"],
        "expires_at": expires.isoformat(),
    })
    return {"code": code, "expires_at": expires.isoformat()}


def _authorized(body: Claim, *, claimed: bool = True) -> dict:
    from src.editorial.requests import requests

    row = requests().get(_key(body.code))
    if (not row or row["kind"] != "handoff" or datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc)
            or (claimed and row.get("claimed_actor") != body.actor)
            or row.get("claimed_actor", body.actor) != body.actor):
        raise HTTPException(404, detail={"codigo": "ERR_NOT_FOUND"})
    return row


async def _service(row: dict):
    from src.core.explainer.editions.service import EditionError
    from src.presentation.api.routers.explainer import get_edition_service

    service = get_edition_service()
    try:
        if row["locale"] == edition_scope.BOTH:
            check = await edition_scope.preflight(service, row["video_id"], row["locale"])
            source_revision = check.get("source_revision")
        else:
            _, _, _, edition = service._prepare(row["video_id"], row["locale"])
            source_revision = edition.source_revision
    except EditionError as exc:
        raise HTTPException(409, detail={"codigo": "ERR_WRONG_STAGE"}) from exc
    if source_revision != row["source_revision"]:
        raise HTTPException(409, detail={"codigo": "ERR_WRONG_STAGE"})
    return service


@router.post("/studio-editions/context")
async def claim_context(body: Claim):
    from src.editorial.requests import update

    async with named_lock("editorial-handoff-" + _key(body.code)):
        row = _authorized(body, claimed=False)
        service = await _service(row)
        from src.core.explainer.editions.service import EditionError
        try:
            context = await edition_scope.context(service, row["video_id"], row["locale"])
        except EditionError as exc:
            raise HTTPException(exc.status, detail={"codigo": "ERR_WRONG_STAGE"}) from exc
        if "claimed_actor" not in row:
            await update(row, claimed_actor=body.actor, state="claimed")
        return context


@router.post("/studio-editions/deliver")
async def deliver(body: Delivery):
    from src.core.explainer.editions.service import EditionError
    from src.editorial.requests import digest, update

    if len(json.dumps(body.output, ensure_ascii=False).encode()) > 1_000_000:
        raise HTTPException(422, detail={"codigo": "ERR_INVALID_INPUT"})
    async with named_lock("editorial-handoff-" + _key(body.code)):
        row = _authorized(body)
        fingerprint = digest(body.model_dump(exclude={"code", "actor"}))
        if row["state"] == "submitted":
            if fingerprint != row["delivery_hash"]:
                raise HTTPException(409, detail={"codigo": "ERR_WRONG_STAGE"})
            return row["result"]
        service = await _service(row)
        try:
            result = await edition_scope.submit(service, row["video_id"], row["locale"],
                                           body.source_revision, body.source_hash, body.output)
        except EditionError as exc:
            raise HTTPException(exc.status, detail={"codigo": "ERR_WRONG_STAGE"}) from exc
        if result["accepted"]:
            await update(row, state="submitted", delivery_hash=fingerprint, result=result)
        return result


@router.post("/studio-editions/status")
async def status(body: Claim):
    row = _authorized(body)
    service = await _service(row)
    locales = edition_scope.CHINESE if row["locale"] == edition_scope.BOTH else (row["locale"],)
    editions = [{key: item[key] for key in ("locale", "status", "job_status", "revision", "progress") if key in item}
                for item in service.list(row["video_id"])["locales"] if item["locale"] in locales]
    if row["locale"] == edition_scope.BOTH:
        return {"locale": edition_scope.BOTH, "editions": editions}
    if not editions:
        raise HTTPException(409, detail={"codigo": "ERR_WRONG_STAGE"})
    return editions[0]
