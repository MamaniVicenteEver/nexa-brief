"""Calendar read without a scan of the recording catalog."""
from datetime import datetime

from pydantic import BaseModel

from src.schedule.application.agenda import PublicationEvent, in_range, list_agenda


class TimelineEpisode(BaseModel):
    episode_id: str
    title: str
    prepare_at: str | None = None
    record_at: str | None = None
    publish_at: str | None = None
    publication_events: list[PublicationEvent]


class Timeline(BaseModel):
    episodes: list[TimelineEpisode]
    total: int


def list_timeline(start: datetime, end: datetime, *, query: str | None = None,
                  category: str | None = None, limit: int = 100) -> Timeline:
    page = list_agenda(query=query, category=category, from_at=start, until_at=end,
                       limit=limit, dated_only=True)
    time_fields = ("prepare_at", "record_at", "publish_at")
    return Timeline(total=page.total, episodes=[
        TimelineEpisode(
            episode_id=item.episode_id, title=item.title,
            publication_events=[event for event in item.publication_events if in_range(event.scheduled_at, start, end)],
            **{field: getattr(item, field) if in_range(getattr(item, field), start, end) else None
               for field in time_fields},
        )
        for item in page.episodes
    ])
