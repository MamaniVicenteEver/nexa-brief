"""Resolve authored thumbnail bases, identities, variants and examples."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from src.config.settings import BASE_DIR

KIT = BASE_DIR / "src/templates/_tools/thumbnail-kit"
LIBRARY_PATH = "/api/v1/showcase/thumbnail-library"
EXCLUDED_CATEGORIES = {"node_motion", "node_actualidad"}

_CATEGORY_ALIASES = {
    "nodemotion": "node_motion", "nodeactualidad": "node_actualidad", "nodenews": "node_actualidad",
    "nodetech": "node_tech", "nodehistory": "node_history", "nodeatlas": "node_atlas",
    "nodeatlas_bol": "node_atlas_bol", "nodeeconomy": "node_economy",
    "nodepolitics": "node_politics", "nodevisual": "node_visual", "nodeaction": "node_action",
}


def category_key(category_path: str) -> str:
    key = category_path.split("/", 1)[0].strip().lower()
    return _CATEGORY_ALIASES.get(key, key)

def read(relative: str):
    path = (KIT / relative).resolve()
    if not path.is_relative_to(KIT.resolve()):
        raise ValueError("Thumbnail resource is outside the kit")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def entries() -> dict[str, dict]:
    rows = read("data/index.json")["recipes"]
    indexed = {row["id"]: row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError("Duplicate thumbnail recipe ID")
    return indexed


def find(recipe_id: str) -> dict:
    row = entries().get(recipe_id)
    if row is None:
        row = next((item for item in entries().values() if item["legacy_id"] == recipe_id), None)
    if row is None:
        raise ValueError("Unknown thumbnail recipe")
    return row


def collection(category_id: str) -> dict:
    category_id = category_key(category_id)
    if not category_id.replace("_", "").isalnum() or category_id in EXCLUDED_CATEGORIES:
        return {"option_count": 2, "allow_shared": False}
    try:
        return read(f"data/collections/{category_id}.json")
    except FileNotFoundError:
        return {"option_count": 2, "allow_shared": True}


def design_policy(category_id: str, design_id: str) -> dict:
    settings = collection(category_id)
    return {**settings, **settings.get("design_overrides", {}).get(design_id, {})}

def option_count(category_id: str, design_id: str) -> int:
    return design_policy(category_id, design_id)["option_count"]


def _merge(base: dict, changes: dict) -> dict:
    result = dict(base)
    for key, value in changes.items():
        if value is None:
            result.pop(key, None)
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def _identity_value(value, palette: dict):
    return palette[value[1:]] if isinstance(value, str) and value.startswith("$") else value


@lru_cache(maxsize=128)
def resolve(recipe_id: str) -> dict:
    row = find(recipe_id)
    base_row = find(row["base_id"])
    base = read(base_row["recipe"])
    variant = read(row["recipe"]) if row["id"] != row["base_id"] else {}
    if variant and variant.get("extends") != base_row["id"]:
        raise ValueError("Thumbnail variant does not match its base")
    if variant.get("base_revision", base["revision"]) != base["revision"]:
        raise ValueError("Thumbnail variant requires another revision of its base")
    guide = _merge(read(str(Path(base_row["recipe"]).with_name("guide.json"))), variant.get("guide", {}))
    identity = read(f"data/identities/{row['category_id']}.json")
    if row["design_id"]:
        identity = _merge(identity, identity.get("design_overrides", {}).get(row["design_id"], {}))
    example = read(row["example"])
    inputs = example["inputs"]
    if inputs["id"] != row["id"]:
        raise ValueError("Thumbnail sample does not match its recipe")
    inputs = {**inputs, "colors": {
        key: inputs.get("colors", {}).get(key) or variant.get("colors", {}).get(key) or identity["colors"][key]
        for key in guide["colors"]
    }}

    layers = {layer["id"]: layer for layer in base["layers"]}
    if len(layers) != len(base["layers"]):
        raise ValueError("Duplicate thumbnail layer ID")
    for key, changes in variant.get("override", {}).items():
        if "id" in changes:
            raise ValueError("Thumbnail layer IDs must remain stable")
        layers[key] = _merge(layers[key], changes)
    for key in variant.get("hide", []):
        del layers[key]
    for layer in variant.get("add", []):
        if layer["id"] in layers:
            raise ValueError("Duplicate variant layer ID")
        layers[layer["id"]] = layer
    order = variant.get("order", list(layers))
    if len(order) != len(layers) or set(order) != set(layers):
        raise ValueError("Thumbnail layer order is incomplete")
    output = []
    for key in order:
        layer = dict(layers[key])
        layer.pop("id")
        for field, group in (("font", "fonts"), ("filter", "treatment")):
            if field in layer:
                layer[field] = _identity_value(layer[field], identity.get(group, {}))
        output.append(layer)
    return {
        "id": row["id"], "revision": variant.get("revision", base["revision"]),
        "base_revision": base["revision"], "size": variant.get("size", base["size"]),
        "inputs": inputs, "layers": output, "guide": guide,
        "examples": example.get("examples", []),
        **({"renderer": base["renderer"]} if "renderer" in base else {}),
    }


def revision(recipe_id: str) -> str:
    data = resolve(recipe_id)
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]


def scoped_entries(category_id: str, design_id: str, *, scope: str = "auto", format: str = "16:9") -> list[dict]:
    category_id = category_key(category_id)
    settings = design_policy(category_id, design_id)
    if category_id in EXCLUDED_CATEGORIES:
        return []
    rows = [row for row in entries().values() if row["format"] == format]
    own = [row for row in rows if row["category_id"] == category_id and row["design_id"] == design_id]
    own.extend(row for row in rows if row["category_id"] == category_id and row["design_id"] is None)
    shared = [row for row in rows if row["shared"] and row["design_id"] is None]
    if scope == "own":
        return own
    if scope == "shared":
        return shared if settings["allow_shared"] else []
    return own + [row for row in shared if row not in own] if settings["allow_shared"] else own


def public_entry(row: dict) -> dict:
    data = resolve(row["id"])
    return {
        **{key: value for key, value in row.items() if key not in ("recipe", "example")},
        "size": data["size"], "revision": revision(row["id"]),
        "preview_url": f"{LIBRARY_PATH}/{row['id']}/image?v={revision(row['id'])}",
    }


def agent_entry(row: dict) -> dict:
    data = resolve(row["id"])
    return {
        **{key: row[key] for key in ("id", "name", "category_id", "design_id", "format", "use_if", "avoid_if")},
        "fields": {group: list(data["inputs"][group]) for group in ("texts", "images", "colors", "framing")
                   if group in data["inputs"]},
        "requires_alpha": [key for key, guide in data["guide"].get("images", {}).items() if guide.get("requiresAlpha")],
    }
