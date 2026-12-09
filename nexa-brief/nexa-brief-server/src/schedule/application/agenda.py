"""Project Schedule episodes and direct editorial productions without changing their state."""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from src.core.data import collection
from src.core.explainer.batches import scheduled_time
from src.core.explainer.catalog import get_video
from src.core.schedule import queue_repository
from src.schedule.application.workflows import list_workflows


class EpisodeStage(BaseModel):
    state: str
    scheduled_at: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None
    progress: float | None = None
    destinations: list[dict] = Field(default_factory=list)


class Episode(BaseModel):
    episode_id: str
    workflow_id: str | None = None
    title: str
    category: str | None = None
    design_id: str | None = None
    video_id: str | None = None
    origin: Literal["web", "mcp", "series", "legacy"]
    status: str
    version: int
    updated_at: str | None = None
    prepare_at: str | None = None
    record_at: str | None = None
    publish_at: str | None = None
    stages: dict[str, EpisodeStage]
    allowed_actions: list[str] = Field(default_factory=list)
    workflow: dict | None = None
    recording_batch_id: str | None = None
    series_id: str | None = None


class Agenda(BaseModel):
    episodes: list[Episode]
    total: int
    offset: int
    limit: int
    status_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Counts after search, category and undated filters, across all dates and statuses.",
    )


STATUS_GROUPS = {
    "ready_record": {"ready", "ready_record"},
    "ready_publish": {"rendered", "pending_channels", "ready_publish"},
}


def _production_stage(production: dict, scheduled_at: str | None = None) -> EpisodeStage:
    state = production.get("state") or "none"
    wait = production.get("agente_wait")
    if wait == "human_review":
        state = "needs_review"
    elif state == "incomplete" and wait == "input" and not production.get("error"):
        state = "needs_input"
    return EpisodeStage(
        state=state, scheduled_at=scheduled_at or production.get("not_before"),
        started_at=production.get("started_at"), finished_at=production.get("finished_at"),
        error=production.get("error"),
    )


def _destinations(row: dict) -> list[dict]:
    output = []
    for entry_id in row.get("queue_entry_ids", []):
        if entry := queue_repository.get(entry_id):
            output.append({
                "entry_id": entry.entry_id, "platform": entry.platform,
                "account_alias": entry.account_alias, "format": entry.format,
                "status": entry.status.value, "error": entry.error, "url": entry.url,
            })
    return output


def from_workflow(row: dict, production: dict | None = None) -> Episode:
    if production is None and row.get("production_id"):
        production = collection("explainer_productions").get(row["production_id"])
    prepare = _production_stage(production or {}, row.get("prepare_at"))
    if row.get("editorial_state"):
        prepare.state = row["editorial_state"]
        if prepare.state == "blocked":
            prepare.error = row.get("error")
    elif not production and row.get("preparation"):
        prepare.state = row.get("preparation_state", "scheduled")
    destinations = _destinations(row)
    state = row.get("state", "scheduled")
    publish_state = row.get("publish_state", "none")
    delivery_states = {entry["status"] for entry in destinations}
    if state != "cancelled" and delivery_states == {"published"}:
        state, publish_state = "done", "published"
    elif state != "cancelled" and delivery_states & {"failed", "outcome_unknown"}:
        state, publish_state = "attention", "failed"
    elif state != "cancelled" and "publishing" in delivery_states:
        state, publish_state = "publishing", "publishing"
    record_state = row.get("record_state", "none")
    actions = []
    if state not in {"cancelled", "done"}:
        if record_state in {"scheduled", "waiting_preparation", "none"} and not destinations:
            actions.append("update")
        if record_state not in {"dispatching", "recording"} and not delivery_states & {"published", "publishing", "outcome_unknown"}:
            actions.append("cancel")
    return Episode(
        episode_id=row["workflow_id"], workflow_id=row["workflow_id"],
        title=row.get("topic") or "Untitled episode",
        category=row.get("category_path"), design_id=row.get("design"), video_id=row.get("video_id"),
        origin=row.get("origin", "legacy"), status=state, version=row.get("version", 1),
        updated_at=row.get("updated_at"), prepare_at=row.get("prepare_at"),
        record_at=row.get("record_at"), publish_at=row.get("publish_at"),
        stages={
            "preparation": prepare,
            "recording": EpisodeStage(state=record_state, scheduled_at=row.get("record_at"),
                started_at=row.get("record_started_at"), finished_at=row.get("record_finished_at"),
                error=row.get("error") if record_state in {"failed", "interrupted"} else None),
            "publication": EpisodeStage(state=publish_state, scheduled_at=row.get("publish_at"),
                error=row.get("error") if publish_state == "failed" else None, destinations=destinations),
        },
        workflow=row, allowed_actions=actions,
        recording_batch_id=row.get("recording_batch_id"), series_id=row.get("series_id"),
    )


def _direct_episode(production: dict) -> Episode:
    production_id = production["production_id"]
    episode_id = hashlib.sha256(f"editorial:{production_id}".encode()).hexdigest()[:20]
    preparation = _production_stage(production)
    video = get_video(production["video_id"]) if production.get("video_id") else None
    status = "preparing"
    if preparation.state in {"failed", "incomplete"}:
        status = "attention"
    elif video and video.ready:
        status = "rendered" if video.rendered else "ready"
    elif preparation.state in {"ready", "done", "needs_review"}:
        status = "awaiting_review"
    return Episode(
        episode_id=episode_id, origin="mcp", status=status, version=1,
        title=production.get("topic") or "", category=production.get("category_path"),
        design_id=production.get("design"), video_id=production.get("video_id"),
        updated_at=production.get("updated_at"), prepare_at=preparation.scheduled_at,
        stages={"preparation": preparation, "recording": EpisodeStage(state="none"),
                "publication": EpisodeStage(state="none")},
    )


def _episodes() -> list[Episode]:
    workflows = list_workflows()
    linked_productions = {row.get("production_id") for row in workflows}
    linked_videos = {row["video_id"] for row in workflows if row.get("video_id")}
    # Include the original MCP flow and its idempotent successor.
    productions = collection("explainer_productions").list()
    by_id = {row["production_id"]: row for row in productions}
    episodes = [from_workflow(row, by_id.get(row.get("production_id"))) for row in workflows]
    episodes.extend(
        _direct_episode(row)
        for row in productions
        if (row.get("mcp_creation_complete") or row.get("origin") == "agente") and row["production_id"] not in linked_productions
        and row.get("video_id") not in linked_videos
    )
    return sorted(episodes, key=lambda item: (item.updated_at or "", item.episode_id), reverse=True)


def matches_category(value: str | None, category: str | None) -> bool:
    return category is None or bool(value and (value == category or value.startswith(category + "/")))


def list_agenda(*, query: str | None = None, status: str | None = None, category: str | None = None,
                from_at: datetime | None = None, until_at: datetime | None = None,
                undated: bool = False, offset: int = 0, limit: int = 50) -> Agenda:
    term = (query or "").strip().casefold()
    status_filter = STATUS_GROUPS.get(status, {status}) if status else None
    counts: Counter[str] = Counter()
    selected = []
    for episode in _episodes():
        if not matches_category(episode.category, category):
            continue
        if term and term not in " ".join((episode.title, episode.category or "", episode.design_id or "")).casefold():
            continue
        times = (episode.prepare_at, episode.record_at, episode.publish_at)
        if undated and any(times):
            continue
        counts[episode.status] += 1
        if status_filter is not None and episode.status not in status_filter:
            continue
        if from_at or until_at:
            if not any(stamp and (from_at is None or scheduled_time(stamp) >= from_at)
                       and (until_at is None or scheduled_time(stamp) < until_at) for stamp in times):
                continue
        selected.append(episode)
    status_counts = dict(counts)
    for key, states in STATUS_GROUPS.items():
        status_counts[key] = sum(counts[state] for state in states)
    return Agenda(episodes=selected[offset:offset + limit], total=len(selected),
                  offset=offset, limit=limit, status_counts=status_counts)


def get_episode(episode_id: str) -> Episode:
    for episode in _episodes():
        if episode.episode_id == episode_id:
            return episode
    raise KeyError(episode_id)
