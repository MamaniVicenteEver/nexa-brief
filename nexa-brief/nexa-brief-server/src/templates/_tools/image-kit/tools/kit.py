#!/usr/bin/env python3
"""Comandos para comprobar, previsualizar y renderizar planes de imagen."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

SERVER_ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(SERVER_ROOT))

from src.adapters.data.local_image_post_resources import LocalImagePostResources  # noqa: E402
from src.core.image_posts.plan import parse_image_plan  # noqa: E402
from src.core.image_posts.designs import list_image_designs  # noqa: E402
from src.core.image_posts.render import build_preview_html  # noqa: E402
from src.core.image_posts.validate import validate_plan  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    catalog = commands.add_parser("designs", help="Lista los paquetes de imagen")
    catalog.add_argument("--category")
    for name in ("check", "preview"):
        command = commands.add_parser(name)
        command.add_argument("plan", type=Path)
        command.add_argument("--media", action="append", default=[], metavar="ASSET_ID=PATH")
        if name == "preview":
            command.add_argument("--slide", required=True)
            command.add_argument("--out", required=True, type=Path)
    commands.add_parser("render", help="Exporta láminas con image_export.py")
    args, remaining = parser.parse_known_args(argv)
    if args.command == "render":
        import image_export
        return image_export.main(remaining)
    if remaining:
        parser.error(f"argumentos desconocidos: {' '.join(remaining)}")

    if args.command == "designs":
        designs = list_image_designs(SERVER_ROOT / "src/designs", args.category)
        print(json.dumps([design.public_dict() for design in designs], ensure_ascii=False, indent=2))
        return 0

    plan = parse_image_plan(json.loads(args.plan.read_text(encoding="utf-8")))
    style = LocalImagePostResources().get_style(plan.category_id, plan.style_id)
    media = {}
    for item in args.media:
        asset_id, separator, file_path = item.partition("=")
        if not separator or not asset_id or not file_path:
            parser.error("--media debe tener el formato ASSET_ID=PATH")
        media[asset_id] = Path(file_path).read_bytes()
    validate_plan(plan, style, media_bytes=media).require()
    if args.command == "preview":
        html = build_preview_html(plan, style, media, slide_id=args.slide)
        args.out.write_text(html, encoding="utf-8")
        print(f"Vista previa: {args.out}")
    else:
        print("Plan de imagen válido")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
