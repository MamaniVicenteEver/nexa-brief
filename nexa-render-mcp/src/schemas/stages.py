"""Typed input payloads for the backend's existing Spanish wire contract."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Source(_Strict):
    title: str = Field(alias="titulo", min_length=3, max_length=200)
    url: str = Field(min_length=8, max_length=500, description="HTTP or HTTPS link to the source.")
    date: str = Field("", alias="fecha", max_length=20, description="Source date, for example 2024-05-01.")


class Segment(_Strict):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,29}$", description="Short, unique segment ID.")
    text: str = Field(min_length=20, max_length=2500, description="Spoken text, following the design instructions.")
    act: str | None = Field(None, min_length=2, max_length=30, description="Narrative act, only when requested by the design.")
    tone: str | None = Field(None, min_length=2, max_length=80, description="Exact tone requested for the act, only when requested.")
    intensity: float | None = Field(None, ge=0, le=1, description="Only when requested by the design.")
    on_screen_question: str | None = Field(None, max_length=120, description="Only in the act that requests it.")
    delivery_note: str | None = Field(None, max_length=240, description="Optional voice direction for designs that request it.")
    chapter: str | None = Field(None, max_length=120, description="Optional chapter for designs that request it.")
    fact_ids: list[Annotated[str, Field(pattern=r"^fact-[a-zA-Z0-9_-]{1,64}$")]] | None = Field(None, max_length=50, description="Research fact IDs when required by the design.")
    visual_intent: str | None = Field(None, max_length=300, description="Optional visual intent for designs that request it.")
    claim_ids: list[Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_-]{0,15}$")]] | None = Field(None, max_length=20, description="Optional research identifiers for designs that request them.")
    loop: Literal["abre", "cierra", "ninguno"] | None = Field(None, description="Optional narrative loop marker, when requested by the design.")


class ScriptPublication(_Strict):
    youtube_title: str = Field(min_length=3, max_length=100)
    youtube_description: str = Field(min_length=3, max_length=400)
    instagram_title: str = Field(min_length=3, max_length=100)
    instagram_description: str = Field(min_length=3, max_length=280)
    facebook_title: str = Field(min_length=3, max_length=100)
    facebook_description: str = Field(min_length=3, max_length=280)
    tiktok_caption: str = Field(min_length=3, max_length=100)


class MediaImage(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$", description="Short image ID.")
    url: str | None = Field(None, min_length=8, max_length=800, description="Direct image URL (JPG, PNG, or WEBP).")
    data_base64: str | None = Field(None, alias="datos_base64", exclude_if=lambda value: value is None,
                                    description="Image bytes uploaded through the MCP, forwarded by the gateway.")
    generated: bool | None = Field(None, alias="generada", exclude_if=lambda value: value is None)
    subject: str = Field(alias="muestra", min_length=5, max_length=300, description="What the image actually shows.")
    license: str = Field(alias="licencia", min_length=2, max_length=300)
    credit: str = Field(alias="credito", min_length=2, max_length=300)


class Clip(_Strict):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,39}$", description="Short clip ID.")
    url: str = Field(min_length=8, max_length=800, description="Direct MP4 clip URL.")
    start_seconds: float | None = Field(None, alias="desde_s", ge=0, le=14400, exclude_if=lambda value: value is None)
    end_seconds: float | None = Field(None, alias="hasta_s", gt=0, le=14400, exclude_if=lambda value: value is None)
    subject: str = Field(alias="muestra", min_length=5, max_length=300, description="What the clip actually shows.")
    license: str = Field(alias="licencia", min_length=2, max_length=300)
    credit: str = Field(alias="credito", min_length=2, max_length=300)


# Final publication package (news design, version 2).

Option = Literal["A", "B", "C"]


class YouTubeTitle(_Strict):
    option: Option = Field(alias="opcion")
    text: str = Field(alias="texto", min_length=3, max_length=100, description="YouTube title, maximum 60 characters.")
    strategy: int = Field(alias="estrategia", ge=1, le=99, description="Hook number from the context's `hooks` list.")
    emotion: str = Field(alias="emocion", min_length=2, max_length=40, description="Emotion matching the selected hook.")


class FacebookCopy(_Strict):
    title: str = Field(alias="titulo", min_length=3, max_length=100)
    first_line: str = Field(alias="primera_linea", min_length=3, max_length=300, description="Maximum 125 characters.")


class TikTokCopy(_Strict):
    text: str = Field(alias="texto", min_length=3, max_length=200, description="Maximum 150 characters.")


class FinalTitles(_Strict):
    youtube: list[YouTubeTitle] = Field(min_length=1, max_length=3)
    selected: Option = Field(default="A", alias="elegido")
    facebook: FacebookCopy
    tiktok: TikTokCopy


class TextThumbnail(_Strict):
    lines: list[str] = Field(alias="lineas", min_length=2, max_length=3, description="Headline lines; 5 to 9 words total.")
    highlight: str = Field(default="", alias="resaltado", description="Accent word, fully contained in one line.")
    pair: Option = Field(default="B", alias="pareja")


class ImageReview(_Strict):
    image: str = Field(alias="imagen", description="Media ID from the context list.")
    verdict: Literal["elegida", "descartada"] = Field(default="elegida", alias="veredicto")
    reason: str = Field(alias="razon", min_length=3, max_length=300)


class ImageThumbnail(_Strict):
    text: str = Field(alias="texto", min_length=2, max_length=120, description="2 to 5 words.")
    image: str = Field(alias="imagen", description="Media ID from the context list, with credit.")
    side: Literal["left", "right"] = Field(default="right", alias="lado")
    composition: str = Field(alias="composicion", min_length=5, max_length=300)
    pair: Option = Field(default="A", alias="pareja")
    review: list[ImageReview] = Field(default_factory=list, alias="revision")


class TabloidThumbnail(_Strict):
    text: str = Field(alias="texto", min_length=2, max_length=120, description="Maximum 6 words.")
    image: str | None = Field(default=None, alias="imagen", description="Media ID from the context list.")
    accent: str = Field(default="", alias="acento")
    figure: str = Field(default="", alias="cifra", description="A numeric figure with a caption, supported by the script.")
    palette: Literal["brand", "alert"] = Field(default="brand", alias="paleta")
    mode: Literal["impact", "split"] = Field(default="impact", alias="modo")
    show_brand: bool = Field(default=False, alias="marca")
    focus: list[float] | None = Field(default=None, alias="foco", description="Normalized [x, y, r] coordinates over the visible photo.")
    pair: Option = Field(default="A", alias="pareja")
    side: Literal["left", "right"] = Field(default="right", alias="lado")
    review: list[ImageReview] = Field(default_factory=list, alias="revision")


class FinalThumbnails(_Strict):
    selected: Option = Field(alias="elegida", description="A = text; B = text and image; C = tabloid.")
    text: TextThumbnail = Field(alias="texto")
    text_image: ImageThumbnail = Field(alias="texto_imagen")
    tabloid: TabloidThumbnail | None = Field(default=None, alias="tabloide")


class FinalChapter(_Strict):
    segment: str = Field(alias="segmento", pattern=r"^s\d{2,3}$", description="Segment ID from the context (s01, s02…).")
    title: str = Field(alias="titulo", min_length=3, max_length=80)


class FinalDescription(_Strict):
    hook: str = Field(alias="gancho", min_length=10, max_length=600)
    context: str = Field(alias="contexto", min_length=10, max_length=1500)
    reflection: str = Field(alias="reflexion", min_length=10, max_length=600)
    question: str = Field(alias="pregunta", min_length=5, max_length=200)
    chapters: list[FinalChapter] = Field(alias="capitulos", min_length=1, max_length=20, description="One chapter per topic; the first is s01.")
    thanks: str | None = Field(default=None, alias="agradecimiento")
    thanks_topic: str = Field(default="", alias="agradecimiento_tema")


class FinalTags(_Strict):
    youtube: list[str] = Field(min_length=1, max_length=20)
    youtube_hashtags: list[str] = Field(alias="hashtags_youtube", min_length=1, max_length=5)
    tiktok: list[str] = Field(min_length=1, max_length=6)
    facebook: list[str] = Field(min_length=1, max_length=4)


class ThumbnailRecipeInputs(_Strict):
    texts: dict[str, str] = Field(default_factory=dict, max_length=30)
    images: dict[str, str] = Field(default_factory=dict, max_length=12, description="Approved media ID for each image field.")
    colors: dict[str, str] = Field(default_factory=dict)
    details: dict[str, bool] = Field(default_factory=dict)
    framing: dict[str, dict[str, float]] = Field(default_factory=dict)
    brand: Literal["logo", "text", "none"] | None = None


class ThumbnailRecipeOption(_Strict):
    option: Option
    recipe_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")
    inputs: ThumbnailRecipeInputs


class ThumbnailRecipeSelection(_Strict):
    options: list[ThumbnailRecipeOption] = Field(min_length=2, max_length=3)
    chosen: Option = "A"
    scope: Literal["auto", "own", "shared"] = "auto"


class FinalPublication(_Strict):
    titles: FinalTitles = Field(alias="titulos")
    thumbnail: FinalThumbnails | None = Field(default=None, alias="miniatura")
    recipe_thumbnails: ThumbnailRecipeSelection | None = None
    description: FinalDescription = Field(alias="descripcion")
    tags: FinalTags = Field(alias="etiquetas")
    pinned_comment: str = Field(alias="comentario_fijado", min_length=10, max_length=600)
