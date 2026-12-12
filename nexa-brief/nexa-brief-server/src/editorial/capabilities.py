"""Resolve support from the same design contracts used by the producers and MCP."""

from src.config.settings import BASE_DIR
from src.core.agente import catalog
from src.core.agente.unified_catalog import video_languages
from src.core.image_posts.carousel_jobs import supported
from src.core.image_posts.designs import list_image_designs


def _video_entry(category: str, design: dict) -> dict:
    return {"id": design["id"], "name": design["nombre"],
            "mcp_cli": category != "node_motion", "external": True,
            "languages": video_languages(design["id"], BASE_DIR / "src/templates")}


def video_catalog():
    return [(category, [_video_entry(category["id"], design) for design in category["disenos"]])
            for category in catalog.load()["categorias"]]


def video_design(category: str, design_id: str) -> dict | None:
    found = catalog.find(category, design_id)
    return _video_entry(category, found[1]) if found else None


def image_catalog(category: str) -> list[dict]:
    return [
        {"id": design.manifest["id"], "name": design.manifest["name"],
         "formats": design.manifest["formats"],
         "post_types": ["image", "carousel"] if supported(design.root) else ["image"]}
        for design in list_image_designs(BASE_DIR / "src/designs", category)
    ]
