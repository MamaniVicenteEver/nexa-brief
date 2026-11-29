"""Check scene examples against actual adapter briefs in an isolated environment.

Run with the candidate backend and gateway source roots on PYTHONPATH, and the
intended test templates selected via TEMPLATES_DIR. This script only reads data.
"""
from importlib import import_module

from nexa_render_mcp.tools.scene_translation import (
    translate_scene_instructions_from_backend,
    translate_scene_to_backend,
)


CASES = (
    ("noticiero", "sandbox-a476d9552a6cf43f01c78eb8", "original", "formato_del_plan", "scene_plan_example"),
    ("atlas_en_movimiento", "atlas-en-movimiento", "v4-atlas", "formato_del_plan", "scene_plan_example"),
    ("mapas_satelitales", "mapas-satelitales", "dynamic", "plan", "scene_plan"),
    ("atlas_cinematico", "atlas-cinematico", "satelite-realista", "plan", "scene_plan"),
    ("rough", "rough", None, "formato", "scene_plan_example"),
    ("cara_a_cara", "cara-a-cara", None, "ejemplo", "scene_plan_example"),
)


def main() -> None:
    for module, design, style, backend_key, public_key in CASES:
        adapter = import_module("src.core.agente.designs." + module)
        record = {
            "topic": "Example geography topic", "description": "", "target_minutes": 2,
            "category_path": "node_atlas", "design": design, "estilo": style,
        }
        if module == "cara_a_cara":
            record["character_id"] = adapter.characters()[0]["id"]
        brief = adapter.brief(record, "escenas")
        translated = translate_scene_instructions_from_backend(design, brief)
        restored = translate_scene_to_backend(design, translated["limites"][public_key])
        if restored != brief["limites"][backend_key]:
            raise AssertionError(f"Scene example does not round-trip for {design}")
        print(f"{design}: OK")


if __name__ == "__main__":
    main()
