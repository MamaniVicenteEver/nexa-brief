"""Recording formats and optional cards for the shared native video engines."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from src.adapters.data.runtime_paths import assert_profile_path
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.explainer.production_templates import managed_recording_category

if TYPE_CHECKING:
    from src.core.explainer.catalog import ExplainerVideo


RECORDING_FORMATS = {
    "vida-en-escena": ("16x9", "9x16"),
    "promo-silhouette": ("16x9",),
    "sovereign-reel": ("16x9", "9x16"),
}


@dataclass(frozen=True)
class OptionalCards:
    intro: bool = False
    outro: bool = False

    def query(self) -> dict[str, str]:
        return {"intro": "1" if self.intro else "0", "outro": "1" if self.outro else "0"}


def _preferences_path(video: ExplainerVideo) -> Path:
    layout = layout_for_settings(settings)
    if (layout.schema_version < 3 or video.design not in RECORDING_FORMATS or video.edition_path is not None
            or video.video_id != video.path.name):
        raise ValueError("El video no admite estas tarjetas")
    category = managed_recording_category(video.path, settings.templates_dir, layout.productions_dir)
    target = layout.data_dir / "explainer" / "optional-cards" / category / f"{video.video_id}.json"
    assert_profile_path(target)
    return target


def read_cards(video: ExplainerVideo) -> OptionalCards:
    target = _preferences_path(video)
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return OptionalCards()
    if not isinstance(raw, dict) or set(raw) != {"intro", "outro"} or any(type(raw[key]) is not bool for key in raw):
        raise ValueError("La selección de tarjetas del video no es válida")
    return OptionalCards(**raw)


def save_cards(video: ExplainerVideo, selection: OptionalCards) -> None:
    from src.adapters.showcase.filesystem import _write

    target = _preferences_path(video)
    target.parent.mkdir(parents=True, exist_ok=True)
    assert_profile_path(target)
    _write(target, {"intro": selection.intro, "outro": selection.outro})
