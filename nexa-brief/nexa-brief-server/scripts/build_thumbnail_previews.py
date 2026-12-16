"""Build only the missing previews for the approved thumbnail catalog."""
from src.core.thumbnails import catalog, render


def main() -> None:
    target = catalog.KIT / "assets/previews"
    target.mkdir(parents=True, exist_ok=True)
    for recipe_id in catalog.entries():
        output = target / f"{recipe_id}-{catalog.revision(recipe_id)}.webp"
        if not output.exists():
            output.write_bytes(render.encode_image(render.render_png(recipe_id), preview=True))
        print(recipe_id, flush=True)


if __name__ == "__main__":
    main()
