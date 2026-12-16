"""Static thumbnail component library in Showcase."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from src.config.settings import settings
from src.core.agent.registry import packages
from src.core.categories import list_categories
from src.core.thumbnails import catalog, render
from src.presentation.api.security import require_internal

router = APIRouter(prefix="/showcase/thumbnail-library", tags=["showcase"], dependencies=[Depends(require_internal)])


class SampleChanges(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texts: dict[str, str] = Field(default_factory=dict, max_length=20)
    colors: dict[str, str] = Field(default_factory=dict, max_length=20)


@router.get("/editor-assets/{asset_path:path}")
def editor_asset(asset_path: str):
    path = Path(asset_path)
    engine = asset_path in {"engine/canvas-renderer.js", "engine/fonts.css"}
    font = path.parent == Path("assets/fonts") and path.suffix in {".woff2", ".woff", ".ttf"}
    sample = path.parent == Path("assets/samples") and path.suffix in {".webp", ".png", ".jpg", ".jpeg"}
    if not (engine or font or sample):
        raise HTTPException(404, "Recurso de miniatura no disponible")
    source = (catalog.KIT / path).resolve()
    if not source.is_relative_to(catalog.KIT.resolve()) or not source.is_file():
        raise HTTPException(404, "Recurso de miniatura no disponible")
    return FileResponse(source, headers={"Cache-Control": "private, max-age=0, must-revalidate"})


@router.get("")
def library():
    rows = catalog.entries()
    categories = list_categories()
    definitions = packages(settings.templates_dir)
    groups = {}
    for category_id, item in categories.items():
        if item.engine != "explainer_kit" or category_id in catalog.EXCLUDED_CATEGORIES:
            continue
        designs = dict.fromkeys([*item.designs, *item.shared_designs])
        for key, design in definitions.items():
            if design.manifest.get("agent_category_id") == category_id:
                designs.setdefault(key)
        groups[category_id] = {"id": category_id, "name": item.display_name, "designs": [
            {"id": key, "name": definitions[key].manifest["name"] if key in definitions else key}
            for key in designs
        ]}
    for row in rows.values():
        group = groups.setdefault(row["category_id"], {
            "id": row["category_id"], "name": catalog.collection(row["category_id"]).get("name", row["category_id"]),
            "designs": [],
        })
        if row["design_id"] and all(d["id"] != row["design_id"] for d in group["designs"]):
            group["designs"].append({"id": row["design_id"], "name": row["design_id"]})
    return {"categories": list(groups.values()), "recipes": [catalog.public_entry(row) for row in rows.values()]}


@router.get("/{recipe_id}")
def recipe_detail(recipe_id: str):
    try:
        row = catalog.find(recipe_id)
        data = catalog.resolve(row["id"])
    except ValueError as exc:
        raise HTTPException(404, "Miniatura no encontrada") from exc
    return {
        **catalog.public_entry(row), "guide": data["guide"],
        "inputs": {group: data["inputs"][group] for group in ("texts", "colors", "images")},
    }


@router.get("/{recipe_id}/image")
def sample_image(recipe_id: str):
    try:
        row = catalog.find(recipe_id)
        generated = catalog.KIT / "assets/previews" / f"{row['id']}-{catalog.revision(row['id'])}.webp"
        if generated.is_file():
            return FileResponse(generated, media_type="image/webp", headers={"Cache-Control": "private, max-age=3600"})
        data = render.encode_image(render.render_png(row["id"]), preview=True)
    except (ValueError, OSError) as exc:
        raise HTTPException(404, "Vista previa no disponible") from exc
    return Response(data, media_type="image/webp", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/{recipe_id}/editor")
def editor_recipe(recipe_id: str):
    try:
        return catalog.resolve(catalog.find(recipe_id)["id"])
    except ValueError as exc:
        raise HTTPException(404, "Miniatura no encontrada") from exc


@router.post("/{recipe_id}/image")
def edited_sample(recipe_id: str, changes: SampleChanges):
    try:
        row = catalog.find(recipe_id)
        recipe = catalog.resolve(row["id"])
        for group, fields in changes.model_dump().items():
            if set(fields) - recipe["inputs"][group].keys() or any(len(value) > 250 for value in fields.values()):
                raise ValueError("La muestra contiene campos inválidos")
        return Response(render.render_png(row["id"], changes.model_dump()), media_type="image/png")
    except (OSError, ValueError) as exc:
        raise HTTPException(422, "No se pudo validar o dibujar la muestra") from exc
