"""Read-only inventory shared by video Schedule views."""
from __future__ import annotations

import threading
import time
from collections import defaultdict

from pydantic import BaseModel, Field

from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.categories import CategoryNode, category_path_for, list_categories


class CategoryCount(BaseModel):
    category: str
    name: str
    ready_record: int
    ready_publish: int
    pending_preparation: int = 0
    children: list[CategoryCount] = Field(default_factory=list)


class CategoryCounts(BaseModel):
    categories: list[CategoryCount]


_lock = threading.Lock()
_cached_key = None
_cached_until = 0.0
_cached_candidates = ()


def recording_candidates(recorder):
    """Share a short catalog scan across Agenda and Grabar, within one profile."""
    from src.schedule.application.recordings import _inventory

    global _cached_key, _cached_until, _cached_candidates
    key = (layout_for_settings(settings).root, recorder)
    with _lock:
        if _cached_key is None or _cached_key[0] != key[0] or _cached_key[1] is not recorder or time.monotonic() >= _cached_until:
            _cached_candidates = tuple(_inventory(recorder, ["9x16"]))
            _cached_key = key
            _cached_until = time.monotonic() + 5
        return _cached_candidates


def invalidate_recordings():
    global _cached_until
    with _lock:
        _cached_until = 0


def canonical_category(value: str | None) -> str | None:
    return (category_path_for(value) or value) if value else None


def category_counts(recorder) -> CategoryCounts:
    from src.schedule.adapters.nodemotion import VIDEO_CATEGORIES
    from src.schedule.application.agenda import _episodes, STATUS_GROUPS

    counts = defaultdict(set)
    for episode in _episodes(recorder):
        category = canonical_category(episode.category)
        if not category:
            continue
        identity = episode.video_id or episode.library_job_id or (episode.workflow or {}).get("scheduled_job_id") or episode.episode_id
        for group, states in STATUS_GROUPS.items():
            if episode.status in states and (group != "ready_publish" or episode.library_job_id):
                path = category
                while path:
                    counts[(path, group)].add(identity)
                    path = path.rpartition("/")[0]

    def category_row(path: str, node: CategoryNode) -> CategoryCount:
        return CategoryCount(
            category=path, name=node.display_name,
            ready_record=len(counts[(path, "ready_record")]),
            ready_publish=len(counts[(path, "ready_publish")]),
            pending_preparation=len(counts[(path, "pending_preparation")]),
            children=[
                category_row(f"{path}/{key}", child) for key, child in node.children.items()
                if path != "node_motion" or f"{path}/{key}" in VIDEO_CATEGORIES
            ],
        )

    return CategoryCounts(categories=[category_row(key, node) for key, node in list_categories().items()])


def pending_publications():
    from src.schedule.application.publications import candidate_rows

    return candidate_rows(pending_only=True)
