"""Use the original static Rough Tabloid layout with recipe inputs."""

from PIL import Image, ImageOps

from src.core.explainer import native_covers, static_thumbnails


def compose(recipe, inputs, media):
    demo, covers = static_thumbnails.showcase_covers()
    spec = covers["rough.thumbnailTabloid"]
    texts = {**recipe["inputs"]["texts"], **inputs.get("texts", {})}
    params = {
        **spec["params"], "text": texts["headline"], "accent": texts.get("accent", ""),
        "bullet": texts["bullet"], "image": "photo" if media is not None else spec["params"]["image"],
    }

    def load_image(name):
        try:
            path = media[name]
        except KeyError as exc:
            raise ValueError("The Rough Tabloid needs an approved episode photograph") from exc
        with Image.open(path) as image:
            return ImageOps.exif_transpose(image).convert("RGB")

    return native_covers.compose_youtube_cover(
        demo, static_thumbnails.FONTS, {**spec, "params": params},
        image_loader=load_image if media is not None else None,
    )
