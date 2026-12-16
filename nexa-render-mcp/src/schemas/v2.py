"""English public input models for the additive v2 MCP contract.

These models intentionally use English field names without aliases. The v2
adapter converts validated values to the backend's existing Spanish wire shape.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .stages import ThumbnailRecipeSelection


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(_Strict):
    title: str = Field(min_length=3, max_length=200)
    url: str = Field(min_length=8, max_length=500, description="HTTP or HTTPS link to the source.")
    date: str = Field("", max_length=20, description="Source date, for example 2024-05-01.")


class Segment(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,29}$", description="Short, unique segment ID.")
    text: str = Field(min_length=20, max_length=2500, description="Spoken text, following the design instructions.")
    act: str | None = Field(None, min_length=2, max_length=30)
    tone: str | None = Field(None, min_length=2, max_length=80)
    intensity: float | None = Field(None, ge=0, le=1)
    on_screen_question: str | None = Field(None, max_length=120)
    delivery_note: str | None = Field(None, max_length=240)
    chapter: str | None = Field(None, max_length=120)
    fact_ids: list[Annotated[str, Field(pattern=r"^fact-[a-zA-Z0-9_-]{1,64}$")]] | None = Field(None, max_length=50)
    visual_intent: str | None = Field(None, max_length=300)
    claim_ids: list[Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_-]{0,15}$")]] | None = Field(None, max_length=20)
    loop: Literal["open", "close", "none"] | None = None


class ScriptPublication(_Strict):
    youtube_title: str = Field(min_length=3, max_length=100)
    youtube_description: str = Field(min_length=3, max_length=400)
    instagram_title: str = Field(min_length=3, max_length=100)
    instagram_description: str = Field(min_length=3, max_length=280)
    facebook_title: str = Field(min_length=3, max_length=100)
    facebook_description: str = Field(min_length=3, max_length=280)
    tiktok_caption: str = Field(min_length=3, max_length=100)


class MediaImage(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")
    url: str | None = Field(None, min_length=8, max_length=800, description="Direct image URL (JPG, PNG, or WEBP).")
    upload_id: str | None = Field(None, pattern=r"^up_[0-9a-f]{40}$",
                                  description="Upload ID from v2_request_media_upload, instead of url.")
    generated: bool = Field(False, description="True when the client generated the image (a reconstruction).")
    subject: str = Field(min_length=5, max_length=300)
    license: str = Field(min_length=2, max_length=300)
    credit: str = Field(min_length=2, max_length=300)

    @model_validator(mode="after")
    def one_source(self):
        if (self.url is None) == (self.upload_id is None):
            raise ValueError("send either url or upload_id")
        return self


class Clip(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$")
    url: str = Field(min_length=8, max_length=800, description="Direct video URL (MP4, or WebM/Ogg from archives).")
    start_seconds: float | None = Field(None, ge=0, le=14400, description="Start of the window to cut from a long film.")
    end_seconds: float | None = Field(None, gt=0, le=14400, description="End of the window; at most 20 seconds after start.")
    subject: str = Field(min_length=5, max_length=300)
    license: str = Field(min_length=2, max_length=300)
    credit: str = Field(min_length=2, max_length=300)


Option = Literal["A", "B", "C"]


class YouTubeTitle(_Strict):
    option: Option
    text: str = Field(min_length=3, max_length=100)
    strategy: int = Field(ge=1, le=99)
    emotion: str = Field(min_length=2, max_length=40)


class FacebookCopy(_Strict):
    title: str = Field(min_length=3, max_length=100)
    first_line: str = Field(min_length=3, max_length=300)


class TikTokCopy(_Strict):
    text: str = Field(min_length=3, max_length=200)


class FinalTitles(_Strict):
    youtube: list[YouTubeTitle] = Field(min_length=1, max_length=3)
    selected: Option = "A"
    facebook: FacebookCopy
    tiktok: TikTokCopy


class TextThumbnail(_Strict):
    lines: list[str] = Field(min_length=2, max_length=3)
    highlight: str = ""
    pair: Option = "B"


class ImageReview(_Strict):
    image: str
    verdict: Literal["selected", "rejected"] = "selected"
    reason: str = Field(min_length=3, max_length=300)


class ImageThumbnail(_Strict):
    text: str = Field(min_length=2, max_length=120)
    image: str
    side: Literal["left", "right"] = "right"
    composition: str = Field(min_length=5, max_length=300)
    pair: Option = "A"
    review: list[ImageReview] = Field(default_factory=list)


class TabloidThumbnail(_Strict):
    text: str = Field(min_length=2, max_length=120)
    image: str | None = None
    accent: str = ""
    figure: str = ""
    palette: Literal["brand", "alert"] = "brand"
    mode: Literal["impact", "split"] = "impact"
    show_brand: bool = False
    focus: list[float] | None = None
    pair: Option = "A"
    side: Literal["left", "right"] = "right"
    review: list[ImageReview] = Field(default_factory=list)


class FinalThumbnails(_Strict):
    selected: Option
    text: TextThumbnail
    text_image: ImageThumbnail
    tabloid: TabloidThumbnail | None = None


class FinalChapter(_Strict):
    segment: str = Field(pattern=r"^s\d{2,3}$")
    title: str = Field(min_length=3, max_length=80)


class FinalDescription(_Strict):
    hook: str = Field(min_length=10, max_length=600)
    context: str = Field(min_length=10, max_length=1500)
    reflection: str = Field(min_length=10, max_length=600)
    question: str = Field(min_length=5, max_length=200)
    chapters: list[FinalChapter] = Field(min_length=1, max_length=20)
    thanks: str | None = None
    thanks_topic: str = ""


class FinalTags(_Strict):
    youtube: list[str] = Field(min_length=1, max_length=20)
    youtube_hashtags: list[str] = Field(min_length=1, max_length=5)
    tiktok: list[str] = Field(min_length=1, max_length=6)
    facebook: list[str] = Field(min_length=1, max_length=4)


class FinalPublication(_Strict):
    titles: FinalTitles
    thumbnail: FinalThumbnails | None = None
    recipe_thumbnails: ThumbnailRecipeSelection | None = None
    description: FinalDescription
    tags: FinalTags
    pinned_comment: str = Field(min_length=10, max_length=600)
