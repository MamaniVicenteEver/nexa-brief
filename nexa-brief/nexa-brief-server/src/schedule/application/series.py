"""Persistent recurring rules, with deterministic workflow admission per local day."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, model_validator
from src.schedule.execution import IMAGE_DESIGNS

from src.core.data import collection
from src.core.explainer.batches import PreparationItem, scheduled_time
from src.core.explainer.runtime import named_lock
from src.schedule.application import workflows
from src.schedule.application.recordings import RenderFormat

_LOOKAHEAD_DAYS = 7


class SeriesRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=150)
    timezone: str = "America/La_Paz"
    weekdays: list[int] = Field(min_length=1, max_length=7)
    start_date: date
    end_date: date | None = None
    preparation: PreparationItem
    prepare_time: time | None = None
    record_time: time | None = None
    publish_time: time | None = None
    formats: list[RenderFormat] = Field(default_factory=lambda: ["9x16"], min_length=1, max_length=2)
    targets: list[workflows.WorkflowTarget] = Field(default_factory=list, max_length=50)
    privacy: Literal["private", "unlisted", "public"] = "private"
    grace_minutes: int | None = Field(default=None, ge=0, le=10080)
    editorial_mode: Literal["legacy", "mcp_cli"] = "legacy"
    agent_model: str | None = None
    reasoning_effort: str | None = None
    generate_images: bool = False

    @model_validator(mode="after")
    def validate_rule(self):
        if self.generate_images and (self.editorial_mode != "mcp_cli" or self.preparation.agent == "claude"
                                     or self.preparation.design not in IMAGE_DESIGNS):
            raise ValueError("Las imágenes generadas requieren Codex y una plantilla compatible.")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Zona horaria desconocida") from exc
        if len(set(self.weekdays)) != len(self.weekdays) or any(not 0 <= day <= 6 for day in self.weekdays):
            raise ValueError("Elige días distintos entre lunes y domingo")
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("El fin de la serie debe ser posterior al inicio")
        if any(value and value.tzinfo is not None for value in (self.prepare_time, self.record_time, self.publish_time)):
            raise ValueError("Las horas de una serie son locales a su zona horaria")
        if self.publish_time and not self.record_time:
            raise ValueError("Selecciona una hora de grabación para publicar")
        if self.publish_time and not self.targets:
            raise ValueError("Selecciona cuentas de publicación explícitas para la serie")
        if any(target.format not in self.formats for target in self.targets):
            raise ValueError("El formato de cada canal debe estar incluido en la grabación")
        if len({(target.platform, target.account_alias, target.format) for target in self.targets}) != len(self.targets):
            raise ValueError("No repitas un canal con el mismo formato")
        return self


class SeriesPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str | None = None
    name: str | None = None
    timezone: str | None = None
    weekdays: list[int] | None = None
    start_date: date | None = None
    end_date: date | None = None
    preparation: PreparationItem | None = None
    prepare_time: time | None = None
    record_time: time | None = None
    publish_time: time | None = None
    formats: list[RenderFormat] | None = None
    targets: list[workflows.WorkflowTarget] | None = None
    privacy: Literal["private", "unlisted", "public"] | None = None
    grace_minutes: int | None = Field(default=None, ge=0, le=10080)
    editorial_mode: Literal["legacy", "mcp_cli"] | None = None
    agent_model: str | None = None
    reasoning_effort: str | None = None
    generate_images: bool | None = None
    effective_from: date | None = None
    expected_version: int | None = Field(default=None, ge=1)


class SeriesAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["pause", "resume"]
    expected_version: int | None = Field(default=None, ge=1)
    cancel_pending: bool = False


class SeriesOccurrence(BaseModel):
    local_date: date
    prepare_at: str | None = None
    record_at: str | None = None
    publish_at: str | None = None
    episode_id: str | None = None
    state: str
    error: str | None = None


class SeriesView(SeriesRule):
    series_id: str | None = None
    status: Literal["active", "paused"] = "active"
    version: int = 1
    created_at: str | None = None
    updated_at: str | None = None
    occurrences: list[SeriesOccurrence] = Field(default_factory=list)


class SeriesPage(BaseModel):
    series: list[SeriesView]
    total: int


def _rows():
    return collection("schedule_series")


def get_series_row(series_id: str) -> dict:
    row = _rows().get(series_id)
    if row is None:
        raise KeyError(series_id)
    return row


def series_uses_publication(row: dict) -> bool:
    return any(rule["rule"].get("publish_time") or rule["rule"].get("targets") for rule in row["rules"])


def _rule_for(row: dict, day: date) -> SeriesRule | None:
    stamp = day.isoformat()
    for revision in reversed(row["rules"]):
        if revision["effective_from"] <= stamp:
            return SeriesRule.model_validate(revision["rule"])
    return None


def _on_date(rule: SeriesRule, day: date, *, active: bool = True) -> SeriesOccurrence | None:
    if day.weekday() not in rule.weekdays or day < rule.start_date or (rule.end_date and day > rule.end_date):
        return None
    prepare = datetime.combine(day, rule.prepare_time or time.min)
    record = datetime.combine(day, rule.record_time) if rule.record_time else None
    if record and record < prepare:
        record += timedelta(days=1)
    publish = datetime.combine(day, rule.publish_time) if rule.publish_time else None
    if publish and record:
        while publish <= record:
            publish += timedelta(days=1)
    try:
        return SeriesOccurrence(local_date=day, state="forecast" if active else "paused",
            prepare_at=scheduled_time(prepare.isoformat(), rule.timezone).isoformat(),
            record_at=scheduled_time(record.isoformat(), rule.timezone).isoformat() if record else None,
            publish_at=scheduled_time(publish.isoformat(), rule.timezone).isoformat() if publish else None)
    except ValueError as exc:
        return SeriesOccurrence(local_date=day, state="attention", error=str(exc))


def _forecasts(row: dict, now: datetime, episodes: dict[str, dict], *, days: int = 14) -> list[SeriesOccurrence]:
    today = now.astimezone(ZoneInfo(row["rules"][-1]["rule"]["timezone"])).date()
    forecasts = []
    for index in range(days):
        day = today + timedelta(days=index)
        old = episodes.get(day.isoformat())
        if old:
            forecasts.append(SeriesOccurrence(local_date=day, state=old["state"], episode_id=old["workflow_id"],
                prepare_at=old.get("prepare_at"), record_at=old.get("record_at"), publish_at=old.get("publish_at")))
        elif (rule := _rule_for(row, day)) and (item := _on_date(rule, day, active=row["status"] == "active")):
            forecasts.append(item)
    return forecasts


def _view(row: dict) -> SeriesView:
    episodes = {item["series_date"]: item for item in workflows._rows().list({"series_id": row["series_id"]})}
    return SeriesView(**row["rules"][-1]["rule"], series_id=row["series_id"], status=row["status"],
        version=row["version"], created_at=row["created_at"], updated_at=row["updated_at"],
        occurrences=_forecasts(row, datetime.now(timezone.utc), episodes))


def list_series() -> SeriesPage:
    series = [_view(row) for row in sorted(_rows().list(), key=lambda row: row["created_at"], reverse=True)]
    return SeriesPage(series=series, total=len(series))


def read_series(series_id: str) -> SeriesView:
    return _view(get_series_row(series_id))


def preview_new_series(rule: SeriesRule) -> SeriesView:
    row = {"rules": [{"effective_from": rule.start_date.isoformat(), "rule": rule.model_dump(mode="json")}],
           "status": "active"}
    return SeriesView(**rule.model_dump(), occurrences=_forecasts(row, datetime.now(timezone.utc), {}))


def _patch_series(row: dict, patch: SeriesPatch) -> dict:
    _verify_version(row, patch.expected_version)
    if patch.request_id and patch.request_id != row["request_id"]:
        raise ValueError("request_id identifica otra serie")
    today = datetime.now(ZoneInfo(row["rules"][-1]["rule"]["timezone"])).date()
    effective = patch.effective_from or today
    if effective < today:
        raise ValueError("Los cambios de una serie se aplican desde hoy o una fecha posterior")
    previous = _rule_for(row, effective) or SeriesRule.model_validate(row["rules"][-1]["rule"])
    changes = patch.model_dump(mode="json", exclude_unset=True, exclude={"effective_from", "expected_version", "request_id"})
    rule = SeriesRule.model_validate({**previous.model_dump(mode="json"), **changes})
    rules = [revision for revision in row["rules"] if revision["effective_from"] < effective.isoformat()]
    rules.append({"effective_from": effective.isoformat(), "rule": rule.model_dump(mode="json")})
    return {**row, "rules": rules}


def _verify_version(row: dict, version: int | None) -> None:
    if version is not None and row["version"] != version:
        raise ValueError("La serie cambió. Vuelve a consultarla")


def preview_series_update(series_id: str, patch: SeriesPatch) -> SeriesView:
    return _view(_patch_series(get_series_row(series_id), patch))


async def create_series(rule: SeriesRule, *, origin: str, actor: str | None) -> SeriesView:
    rule_data = rule.model_dump(mode="json")
    key = hashlib.sha256(f"series:{rule.request_id}".encode()).hexdigest()[:20]
    fingerprint = hashlib.sha256(json.dumps(rule_data, sort_keys=True).encode()).hexdigest()
    async with named_lock("schedule-series"):
        rows = _rows()
        if old := rows.get(key):
            if old["request_hash"] != fingerprint:
                raise ValueError("request_id ya pertenece a otra serie")
            return _view(old)
        stamp = datetime.now(timezone.utc).isoformat()
        row = {"series_id": key, "request_id": rule.request_id, "request_hash": fingerprint,
               "rules": [{"effective_from": rule.start_date.isoformat(), "rule": rule_data}],
               "status": "active", "version": 1, "origin": origin, "actor": actor,
               "created_at": stamp, "updated_at": stamp}
        await rows.insert(row)
        return _view(row)


async def update_series(series_id: str, patch: SeriesPatch, *, authorize: Callable[[dict], None] | None = None) -> SeriesView:
    async with named_lock("schedule-series"):
        current = get_series_row(series_id)
        if authorize is not None:
            authorize(current)
        row = _patch_series(current, patch)
        updated = await _rows().update(series_id, {"rules": row["rules"], "version": row["version"] + 1,
                                                  "updated_at": datetime.now(timezone.utc).isoformat()})
        return _view(updated)


async def apply_series_action(series_id: str, body: SeriesAction, *, authorize: Callable[[dict], None] | None = None) -> SeriesView:
    async with named_lock("schedule-series"):
        row = get_series_row(series_id)
        if authorize is not None:
            authorize(row)
        _verify_version(row, body.expected_version)
        status = "paused" if body.action == "pause" else "active"
        if row["status"] != status:
            row = await _rows().update(series_id, {"status": status, "version": row["version"] + 1,
                                                  "updated_at": datetime.now(timezone.utc).isoformat()})
        if status == "paused" and body.cancel_pending:
            for episode in workflows._rows().list({"series_id": series_id}):
                if episode["state"] not in {"scheduled", "ready", "rendered", "pending_channels", "publication_scheduled"}:
                    continue
                try:
                    await workflows.update_workflow(episode["workflow_id"], workflows.WorkflowPatch(cancel=True))
                except ValueError:
                    # Its state changed while pausing; the active stage keeps its owner.
                    continue
        return _view(row)


async def materialize_series(producer, now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    async with named_lock("schedule-series"):
        for row in _rows().list({"status": "active"}):
            series_id = row["series_id"]
            episodes = {item["series_date"]: item for item in workflows._rows().list({"series_id": series_id})}
            for item in _forecasts(row, now, episodes, days=_LOOKAHEAD_DAYS):
                if item.state != "forecast" or item.prepare_at is None:
                    continue
                local = item.local_date.isoformat()
                rule = _rule_for(row, item.local_date)
                if rule is None:
                    continue
                editorial = {key: value for key, value in rule.model_dump().items()
                             if key in {"editorial_mode", "agent_model", "reasoning_effort", "generate_images"}
                             and key in workflows.WorkflowRequest.model_fields}
                payload = workflows.WorkflowRequest(
                    request_id=f"series:{series_id}:{local}", preparation=rule.preparation,
                    prepare_at=item.prepare_at, record_at=item.record_at, publish_at=item.publish_at,
                    timezone=rule.timezone, formats=rule.formats, targets=rule.targets, privacy=rule.privacy,
                    grace_minutes=rule.grace_minutes,
                    **editorial,
                )
                await workflows.create_workflow(payload, producer, origin="series", actor=row.get("actor"),
                    metadata={"series_id": series_id, "series_date": local})
