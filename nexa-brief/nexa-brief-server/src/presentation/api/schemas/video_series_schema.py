"""API input for a recording and one publication destination."""
from typing import Annotated, Literal

from pydantic import BaseModel, Field

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")]


class SeriesDraft(BaseModel):
    job_id: Identifier
    format: Literal["9x16", "16x9"]
    platform: Literal["youtube", "tiktok"]
    account_alias: Identifier
    split: bool = True
    count: int | None = Field(None, ge=2, le=60)
    target_seconds: int = Field(90, ge=1, le=600)
    boundaries_ms: list[int] | None = Field(None, max_length=59)


class SeriesSchedule(BaseModel):
    first: str | None = Field(None, max_length=48)
    timezone: str = Field("America/La_Paz", max_length=80)
    interval_minutes: int = Field(120, ge=1, le=10080)
    overrides: dict[int, str] = Field(default_factory=dict, max_length=59)


class SeriesDelivery(SeriesSchedule):
    privacy: Literal["public", "private", "unlisted", "friends_only"]


class SeriesAdjustment(BaseModel):
    at: str | None = Field(None, max_length=48)
