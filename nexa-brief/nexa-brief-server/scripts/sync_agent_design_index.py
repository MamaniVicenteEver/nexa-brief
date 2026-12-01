"""Synchronize the packaged-design section of the public template index."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.core.agent.registry import packages

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
TEMPLATES = SOURCE_ROOT / "templates"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the index requires an update.")
    args = parser.parse_args()
    path = TEMPLATES / "templates.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    index = {}
    for ident, package in sorted(packages(TEMPLATES).items()):
        manifest = package.manifest
        index[ident] = {
            "title": manifest["name"],
            "description": manifest["description"],
            "category_id": manifest.get("agent_category_id") or manifest.get("category_path", manifest["category"]),
            "type": manifest.get("agent_scene_schema") or manifest["native_scene_schema"],
            "preview_url": manifest["preview_url"],
            "flow": (package.flow_dir / "flow.json").relative_to(SOURCE_ROOT).as_posix(),
        }
    if data.get("agent_designs") == index:
        return 0
    if args.check:
        print("The agent_designs section in templates.json is out of date.")
        return 1
    data["agent_designs"] = index
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
