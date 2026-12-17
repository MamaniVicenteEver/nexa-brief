"""Validated thumbnail recipe instances stored with a video's publication."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import catalog

Option = Literal["A", "B", "C"]
_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".avif"}
_SIMPLE_NAME = re.compile(r"[\w .-]{1,180}\Z")


class RecipeInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    texts: dict[str, str] = Field(default_factory=dict, max_length=30)
    images: dict[str, str] = Field(default_factory=dict, max_length=12)
    colors: dict[str, str] = Field(default_factory=dict, max_length=16)
    details: dict[str, bool] = Field(default_factory=dict, max_length=12)
    framing: dict[str, dict[str, float]] = Field(default_factory=dict, max_length=8)
    brand: Literal["logo", "text", "none"] | None = None


class RecipeProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    option: Option
    recipe_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")
    inputs: RecipeInputs
    revision: str | None = Field(default=None, pattern=r"^[a-f0-9]{16}$")


class RecipeSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    options: list[RecipeProposal] = Field(min_length=2, max_length=3)
    chosen: Option = "A"
    scope: Literal["auto", "shared", "own"] = "auto"

    @model_validator(mode="after")
    def _ordered_options(self):
        if [item.option for item in self.options] != list("ABC"[:len(self.options)]):
            raise ValueError("Provide A and B, followed by C when enabled")
        if self.chosen not in [item.option for item in self.options]:
            raise ValueError("The selected thumbnail is not available")
        return self


def headline(proposal: RecipeProposal) -> str:
    texts = proposal.inputs.texts
    for keys in (
        ("headline",), ("line1", "line2"), ("question", "link", "keycap"),
        ("start", "action", "topic"), ("name", "epithet"), ("year", "topic"),
    ):
        if value := " ".join(texts[key].strip("* ") for key in keys if texts.get(key)):
            return value
    return next((value.strip("* ") for value in texts.values() if value.strip("* ")), "")


def media_path(root: Path, filename: str) -> Path:
    folder = root / "assets/media"
    path = folder / filename
    if (not _SIMPLE_NAME.fullmatch(filename) or path.name != filename or
            path.suffix.lower() not in _IMAGE_EXTENSIONS or
            not path.resolve().is_relative_to(root.resolve()) or path.is_symlink() or not path.is_file()):
        raise ValueError(f"Invalid episode image: {filename}")
    return path


def _approved_images(licenses: list[dict], *, alpha: bool = False) -> dict[str, str]:
    result = {}
    for item in licenses:
        asset = item.get("archivo") or item.get("file")
        if asset and item.get("id"):
            filename = Path(asset).name
            cutout = item.get("archivo_alfa") if alpha else None
            selected = Path(cutout).name if cutout else filename
            result[item["id"]] = selected
            result[filename] = selected
            result[selected] = selected
    return result


def _validate_inputs(row: dict, inputs: RecipeInputs, root: Path, approved: dict[str, str],
                     cutouts: dict[str, str]) -> RecipeInputs:
    recipe = catalog.resolve(row["id"])
    defaults = recipe["inputs"]
    brand = inputs.brand or defaults.get("brand")
    if inputs.brand is not None and "brand" not in defaults:
        raise ValueError(f"{row['name']} has no configurable brand mode")
    for group in ("texts", "images", "colors", "details", "framing"):
        submitted = getattr(inputs, group)
        invalid = submitted.keys() - defaults.get(group, {}).keys()
        if invalid:
            raise ValueError(f"Unknown {group} for {row['name']}: {', '.join(sorted(invalid))}")
    for key, value in inputs.colors.items():
        if not re.fullmatch(r"#[a-fA-F0-9]{6}", value):
            raise ValueError(f"Invalid color for {key}")
    for key, value in inputs.framing.items():
        if set(value) - {"x", "y", "zoom"}:
            raise ValueError(f"Unsupported framing field for {key}")
        for axis, amount in value.items():
            lower, upper = (1, 3) if axis == "zoom" else (0, 100)
            if not lower <= amount <= upper:
                raise ValueError(f"Invalid {axis} framing for {key}")

    texts = dict(inputs.texts)
    text_guide = recipe["guide"].get("texts", {})
    # Brand text is a design default. Editorial text must come from the episode.
    for key in defaults["texts"]:
        if key in {"brand", "channel"}:
            continue
        if text_guide.get(key, {}).get("optional"):
            texts.setdefault(key, "")
        elif not texts.get(key, "").strip():
            raise ValueError(f"{row['name']} requires text for {key}")
    for key, value in texts.items():
        if len(value) > 220 or value.count("*") % 2:
            raise ValueError(f"Invalid text in {key}")

    images = {}
    for key in defaults["images"]:
        if key == "logo":
            if key in inputs.images:
                raise ValueError("The logo is supplied by the recipe")
            continue
        asset = inputs.images.get(key)
        requires_alpha = recipe["guide"].get("images", {}).get(key, {}).get("requiresAlpha")
        available = cutouts if requires_alpha else approved
        if not asset or asset not in available:
            raise ValueError(f"{row['name']} requires an approved episode image for {key}")
        filename = available[asset]
        path = media_path(root, filename)
        try:
            with Image.open(path) as image:
                if requires_alpha:
                    if "A" not in image.getbands() and "transparency" not in image.info:
                        raise ValueError(f"{key} requires an image with transparency")
                    low, high = image.convert("RGBA").getchannel("A").getextrema()
                    if low == 255 or high == 0:
                        raise ValueError(f"{key} requires a transparent cutout")
        except OSError as exc:
            raise ValueError(f"Invalid image for {key}") from exc
        images[key] = filename
    return inputs.model_copy(update={"texts": texts, "images": images, "brand": brand})


def prepare(root: Path, selection: RecipeSelection, *, category_id: str, design_id: str,
            licenses: list[dict]) -> RecipeSelection:
    settings = catalog.design_policy(category_id, design_id)
    if len(selection.options) > settings["option_count"]:
        raise ValueError(f"This design accepts at most {settings['option_count']} thumbnail proposals")
    available = {row["id"]: row for row in catalog.scoped_entries(category_id, design_id, scope=selection.scope)}
    approved = _approved_images(licenses)
    cutouts = _approved_images(licenses, alpha=True)
    options = []
    for item in selection.options:
        row = catalog.find(item.recipe_id)
        if row["id"] not in available:
            raise ValueError(f"{row['name']} is unavailable for this collection and format")
        inputs = _validate_inputs(row, item.inputs, root, approved, cutouts)
        options.append(item.model_copy(update={"recipe_id": row["id"], "revision": catalog.revision(row["id"]), "inputs": inputs}))
    if len({item.recipe_id for item in options}) != len(options):
        raise ValueError("Choose a different recipe for each thumbnail option")
    return selection.model_copy(update={"options": options})


def specs(selection: RecipeSelection) -> dict[str, dict]:
    result = {}
    for option in selection.options:
        row = catalog.find(option.recipe_id)
        result[option.option] = {
            "component": f"thumbnail.{row['id']}",
            "option": option.option,
            "layout": {},
            "params": {"text": headline(option)},
            "intro_ref": None,
            "intro_params": {"text": headline(option)},
            "label": row["name"],
            "recipe": option,
        }
    return result
