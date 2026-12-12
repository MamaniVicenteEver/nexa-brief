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


class PublicationEvent(BaseModel):
    entry_id: str
    series_id: str
    scheduled_at: str
    platform: str
    account_alias: str
    locale: str | None = None
    part: int | None = None
    total: int | None = None
    status: str
    url: str | None = None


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
    publication_events: list[PublicationEvent] = Field(default_factory=list)
    library_job_id: str | None = None
    demo: bool = False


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
    "pending_preparation": {"preparing", "awaiting_review", "needs_review", "needs_input", "waiting_preparation"},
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
    demo = bool(row.get("motion_demo"))
    if demo and state == "rendered":
        state = "recorded"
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
        origin=row.get("origin", "legacy"), status=state, version=row.get("version", 1), demo=demo,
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


def _direct_episode(production: dict, candidate=None, *, inspect_video=True) -> Episode:
    production_id = production["production_id"]
    episode_id = hashlib.sha256(f"editorial:{production_id}".encode()).hexdigest()[:20]
    preparation = _production_stage(production)
    video = get_video(production["video_id"]) if inspect_video and candidate is None and production.get("video_id") else None
    status = "preparing"
    if preparation.state in {"failed", "incomplete"}:
        status = "attention"
    elif candidate and candidate.status in {"ready", "reusable"}:
        status = "rendered" if candidate.status == "reusable" else "ready"
    elif video and video.ready:
        status = "rendered" if video.rendered else "ready"
    elif preparation.state in {"ready", "done", "needs_review"}:
        status = "awaiting_review"
    return Episode(
        episode_id=episode_id, origin="mcp", status=status, version=1,
        title=production.get("topic") or "", category=production.get("category_path"),
        design_id=production.get("design"), video_id=production.get("video_id"),
        updated_at=production.get("updated_at"), prepare_at=preparation.scheduled_at,
        stages={"preparation": preparation, "recording": EpisodeStage(state="done" if status == "rendered" else "none"),
                "publication": EpisodeStage(state="none")},
    )


def _episodes(recorder=None, *, dated_only=False) -> list[Episode]:
    from src.schedule.application.inventory import canonical_category, pending_publications, recording_candidates
    from src.core.content_registry import recording_catalog_snapshot
    from src.core.explainer.production_templates import catalog_definition_snapshot

    candidates = recording_candidates(recorder) if recorder is not None else ()
    by_video = {candidate.video_id: candidate for candidate in candidates}
    workflows = list_workflows()
    linked_productions = {row.get("production_id") for row in workflows}
    linked_videos = {row["video_id"] for row in workflows if row.get("video_id")}
    # Include the original MCP flow and its idempotent successor.
    productions = collection("explainer_productions").list()
    by_id = {row["production_id"]: row for row in productions}
    episodes = [from_workflow(row, by_id.get(row.get("production_id"))) for row in workflows]
    episodes.extend(
        _direct_episode(row, by_video.get(row.get("video_id")), inspect_video=not dated_only)
        for row in productions
        if (not dated_only or row.get("not_before"))
        and (row.get("mcp_creation_complete") or row.get("origin") == "agente") and row["production_id"] not in linked_productions
        and row.get("video_id") not in linked_videos
    )
    if recorder is not None:
        represented = {episode.video_id for episode in episodes
                       if episode.video_id and episode.status != "cancelled"}
        for candidate in candidates:
            if candidate.video_id in represented:
                continue
            status = {"ready": "ready", "reusable": "rendered", "needs_review": "awaiting_review"}.get(candidate.status)
            if candidate.motion_revision or candidate.demo:
                status = {
                    "rendered": "recorded", "in_progress": "recording",
                }.get(candidate.status, status)
            if status is None:
                continue
            preparation = EpisodeStage(
                state="needs_review" if status == "awaiting_review" else "ready",
                error=candidate.reason if status == "awaiting_review" else None,
            )
            recording = EpisodeStage(
                state={"rendered": "done", "recorded": "done", "recording": "recording"}.get(status, "none"),
            )
            episode_id = hashlib.sha256(f"catalog:{candidate.video_id}".encode()).hexdigest()[:20]
            episodes.append(Episode(
                episode_id=episode_id, title=candidate.title, category=candidate.category,
                design_id=candidate.design_id, video_id=candidate.video_id,
                origin="legacy", status=status, version=1, demo=candidate.demo,
                stages={"preparation": preparation, "recording": recording, "publication": EpisodeStage(state="none")},
            ))
            represented.add(candidate.video_id)
    if recorder is not None:
        by_identity = {item.video_id: item for item in episodes if item.video_id and item.status != "cancelled"}
        by_job = {(item.workflow or {}).get("scheduled_job_id"): item for item in episodes if item.status != "cancelled"}
        with catalog_definition_snapshot(), recording_catalog_snapshot():
            publications = pending_publications()
        for item in publications:
            identity = item.video_id or item.job_id
            represented = by_job.get(item.job_id) or by_identity.get(identity)
            if represented is not None:
                represented.library_job_id = item.job_id
                if represented.status == "recorded":
                    represented.status = "rendered"
                continue
            episodes.append(Episode(
                episode_id=publication_episode_id(identity), title=item.title, category=item.category,
                design_id=item.design_id, video_id=item.video_id, origin="legacy", status="rendered", version=1,
                stages={"preparation": EpisodeStage(state="ready"), "recording": EpisodeStage(state="done"),
                        "publication": EpisodeStage(state="none")}, library_job_id=item.job_id,
            ))
    for episode in episodes:
        episode.category = canonical_category(episode.category)
    _attach_scheduled_deliveries(episodes)
    return sorted(episodes, key=lambda item: (item.updated_at or "", item.episode_id), reverse=True)


def publication_episode_id(identity: str) -> str:
    return hashlib.sha256(f"pending-publication:{identity}".encode()).hexdigest()[:20]


def _attach_scheduled_deliveries(episodes: list[Episode]) -> None:
    """Read the existing queue. A publication marker is never a second delivery."""
    from src.schedule.application.inventory import canonical_category

    queued = queue_repository.list_series_entries()
    if not queued:
        return
    jobs = {row["job_id"]: row for row in collection("jobs").list()}
    by_job: dict[str, Episode] = {}
    by_video: dict[str, list[Episode]] = {}
    for episode in episodes:
        job_id = (episode.workflow or {}).get("scheduled_job_id") or episode.library_job_id
        if job_id and episode.status != "cancelled":
            by_job.setdefault(job_id, episode)
        if episode.video_id and episode.status != "cancelled":
            by_video.setdefault(episode.video_id, []).append(episode)
    standalone: dict[str, Episode] = {}
    attached: list[Episode] = []
    for row in queued:
        if not row.scheduled_at or not row.series_id or row.status.value == "cancelled":
            continue
        job = jobs.get(row.job_id, {})
        video_id = job.get("video_id") or job.get("draft_id")
        related = by_video.get(video_id, [])
        parent = by_job.get(row.job_id) or (related[0] if len(related) == 1 else None)
        if parent is None:
            identity = video_id or row.job_id
            if identity not in standalone:
                standalone[identity] = Episode(
                    episode_id=hashlib.sha256(f"queued-video:{identity}".encode()).hexdigest()[:20],
                    title=job.get("title") or row.job_id or "Video",
                    category=canonical_category(job.get("category")), design_id=job.get("design"), video_id=video_id,
                    origin="web", version=1, status="scheduled", updated_at=row.updated_at,
                    stages={name: EpisodeStage(state="none") for name in ("preparation", "recording", "publication")},
                )
            parent = standalone[identity]
        if not parent.publication_events:
            attached.append(parent)
        parent.publication_events.append(PublicationEvent(
            entry_id=row.entry_id, series_id=row.series_id, scheduled_at=row.scheduled_at,
            platform=row.platform, account_alias=row.account_alias, locale=job.get("locale"),
            part=row.series_part if (row.series_total or 0) > 1 else None,
            total=row.series_total if (row.series_total or 0) > 1 else None,
            status=row.status.value, url=row.url,
        ))
    for item in attached:
        item.publication_events.sort(key=lambda entry: (entry.scheduled_at, entry.entry_id))
        active = {entry.status for entry in item.publication_events}
        if active & {"failed", "outcome_unknown"}:
            item.status = "attention"
        elif "publishing" in active:
            item.status = "publishing"
        elif "queued" in active and item.status in {"done", "rendered", "scheduled"}:
            item.status = "scheduled"
        elif active == {"published"} and item.workflow is None:
            item.status = "done"
        if item.workflow is None and "publication" in item.stages:
            item.stages["publication"].state = "published" if item.status == "done" else item.status
    episodes.extend(standalone.values())


def matches_category(value: str | None, category: str | None) -> bool:
    return category is None or bool(value and (value == category or value.startswith(category + "/")))


def in_range(value: str | None, start: datetime | None, end: datetime | None) -> bool:
    if not value:
        return False
    try:
        stamp = scheduled_time(value)
    except ValueError:
        # A historical malformed stamp should not hide valid calendar entries.
        return False
    return (start is None or stamp >= start) and (end is None or stamp < end)


def list_agenda(*, query: str | None = None, status: str | None = None, category: str | None = None,
                from_at: datetime | None = None, until_at: datetime | None = None,
                undated: bool = False, offset: int = 0, limit: int = 50, recorder=None, dated_only=False,
                actionable=False, demo: bool | None = None) -> Agenda:
    term = (query or "").strip().casefold()
    status_filter = STATUS_GROUPS.get(status, {status}) if status else None
    counts: Counter[str] = Counter()
    publishable = set()
    selected = []
    for episode in _episodes(recorder, dated_only=dated_only):
        if not matches_category(episode.category, category) or (demo is not None and episode.demo != demo):
            continue
        if term and term not in " ".join((episode.title, episode.category or "", episode.design_id or "", *(event.locale or "" for event in episode.publication_events))).casefold():
            continue
        times = (episode.prepare_at, episode.record_at, episode.publish_at, *(e.scheduled_at for e in episode.publication_events))
        if undated and any(times):
            continue
        counts[episode.status] += 1
        if episode.status in STATUS_GROUPS["ready_publish"] and episode.library_job_id:
            identity = episode.video_id or episode.library_job_id or (episode.workflow or {}).get("scheduled_job_id") or episode.episode_id
            publishable.add(identity)
        if actionable and status == "ready_publish" and not episode.library_job_id:
            continue
        if status_filter is not None and episode.status not in status_filter:
            continue
        if from_at or until_at:
            if not any(in_range(stamp, from_at, until_at) for stamp in times):
                continue
        selected.append(episode)
    status_counts = dict(counts)
    for key, states in STATUS_GROUPS.items():
        status_counts[key] = len(publishable) if key == "ready_publish" else sum(counts[state] for state in states)
    return Agenda(episodes=selected[offset:offset + limit], total=len(selected),
                  offset=offset, limit=limit, status_counts=status_counts)


def get_episode(episode_id: str, recorder=None) -> Episode:
    for episode in _episodes(recorder):
        if episode.episode_id == episode_id:
            return episode
    raise KeyError(episode_id)
