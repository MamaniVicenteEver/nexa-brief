"""Contratos de entrada del chat de promociones."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.core.draft_details import PLATFORMS, PlatformDetails
from src.core.publication_text import strip_copies


class CreateSession(BaseModel):
    template_id: str
    message: str = Field(min_length=1, max_length=12000)
    provider: Literal["codex", "claude"] | None = None


class SendMessage(BaseModel):
    message: str = Field(min_length=1, max_length=12000)


class ApproveSession(BaseModel):
    revision: int = Field(ge=1)


class ReplacePromoMediaRequest(BaseModel):
    revision: int = Field(ge=1, strict=True)
    scene: int = Field(ge=1, le=200, strict=True)
    slot: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
    asset_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")


class PromoPublication(BaseModel):
    model_config = ConfigDict(extra="forbid")
    copies: dict[str, PlatformDetails] = Field(min_length=5, max_length=5)
    thumbnail_a: str = Field(min_length=1, max_length=100)
    thumbnail_b: str = Field(min_length=1, max_length=100)
    selected: Literal["A", "B"] = "A"

    @model_validator(mode="after")
    def require_editorial(self):
        self.copies = strip_copies(self.copies)
        self.thumbnail_a = self.thumbnail_a.strip()
        self.thumbnail_b = self.thumbnail_b.strip()
        if (set(self.copies) != set(PLATFORMS)
                or any(not copy.title or not copy.description for copy in self.copies.values())
                or not self.thumbnail_a or not self.thumbnail_b
                or self.thumbnail_a.casefold() == self.thumbnail_b.casefold()):
            raise ValueError("Se necesitan textos para cinco destinos y dos miniaturas distintas")
        return self


class AuthoredPromoPlan(BaseModel):
    """Inputs authored over MCP; the native producer owns media, preview and approval."""
    model_config = ConfigDict(extra="forbid")
    reply: str = Field(min_length=1, max_length=1000)
    brief: dict
    research: dict
    guion: dict
    media_plan: dict
    sources: list[Annotated[str, Field(min_length=12, max_length=2048, pattern=r"^https://[^\s]+$")]] = Field(
        min_length=2, max_length=8
    )
    publication: PromoPublication

    @model_validator(mode="after")
    def bound_plan(self):
        if len(self.model_dump_json().encode()) > 80_000:
            raise ValueError("El plan de Editorial supera el límite de 80 KB")
        return self
