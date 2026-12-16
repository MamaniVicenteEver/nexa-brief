from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image

from src.core.explainer import static_thumbnails
from src.core.thumbnails import catalog, proposals


@pytest.mark.asyncio
async def test_library_lists_all_bases_variants_and_movie_designs(api_client):
    response = await api_client.get(catalog.LIBRARY_PATH)
    assert response.status_code == 200
    data = response.json()
    recipes = data["recipes"]
    assert len(recipes) == 37
    assert sum(card["id"] == card["base_id"] for card in recipes) == 31
    assert sum(card["format"] == "9:16" for card in recipes) == 4
    assert sum(card["category_id"] == "node_tech" for card in recipes) == 4
    categories = {card["id"]: card for card in data["categories"]}
    assert [item["id"] for item in categories["node_tech"]["designs"]] == ["rough"]
    assert len(categories["node_history"]["designs"]) > 1
    for recipe in recipes:
        response = await api_client.get(recipe["preview_url"])
        assert response.status_code == 200, recipe["id"]
        with Image.open(BytesIO(response.content)) as image:
            assert image.format == "WEBP"
    detail = (await api_client.get(f"{catalog.LIBRARY_PATH}/face-of-the-company")).json()
    assert detail["base_id"] == "imperial-header"
    assert detail["guide"]["images"]["portrait"]["requiresAlpha"]


def _requested_options():
    return [
        {
            "option": "A", "recipe_id": "question-and-object",
            "inputs": {"texts": {"start": "¿QUIÉN", "action": "CLONÓ", "topic": "TU VOZ?", "series": "AUDIO SINTÉTICO"},
                       "images": {"object": "approved-object"}},
        },
        {
            "option": "B", "recipe_id": "disputed-key",
            "inputs": {"texts": {"question": "¿QUIÉN", "link": "TIENE EL", "keycap": "CONTROL?"},
                       "images": {"hands": "approved-object"}},
        },
    ]


def test_recipe_proposals_keep_selection_and_export_same_jpeg(tmp_path, monkeypatch):
    root = tmp_path / "episode"
    media = root / "assets/media"
    media.mkdir(parents=True)
    artwork = Image.new("RGBA", (400, 300), (255, 200, 0, 0))
    artwork.paste((10, 20, 40, 255), (100, 50, 300, 250))
    artwork.save(media / "object.png")
    selection = proposals.RecipeSelection.model_validate({"options": _requested_options(), "chosen": "B"})
    prepared = proposals.prepare(root, selection, category_id="node_tech", design_id="rough",
                                 licenses=[{"id": "approved-object", "archivo": "object.png"}])
    variants = proposals.specs(prepared)
    assert list(variants) == ["A", "B"]
    assert variants["B"]["intro_ref"] is None
    assert variants["B"]["recipe"].inputs.images == {"hands": "object.png"}
    video = SimpleNamespace(path=root, edition_path=None, video_id="episode", locale="es-419", revision=None)
    monkeypatch.setattr(static_thumbnails, "storage", lambda video: root / "covers")

    def render_png(recipe_id, inputs, paths):
        assert paths
        stream = BytesIO()
        artwork.save(stream, format="PNG")
        return stream.getvalue()

    monkeypatch.setattr("src.core.thumbnails.render.render_png", render_png)
    package = SimpleNamespace(recipe_thumbnails=prepared)
    assert static_thumbnails.chosen(video, variants, package) == "B"
    preview = static_thumbnails.jpeg(video, variants["B"])
    version = static_thumbnails.fingerprint(video, variants["B"])
    assert not static_thumbnails.exported_path(video, "B", version).exists()
    selected = static_thumbnails.export(video, variants, "B", root / "recording")
    assert selected.read_bytes() == preview
    static_thumbnails.choose(video, "A")
    assert static_thumbnails.chosen(video, variants, package) == "A"


def test_category_policy_controls_third_recipe(tmp_path, monkeypatch):
    options = [
        {"option": letter, "recipe_id": recipe, "inputs": {}}
        for letter, recipe in zip("ABC", ("question-and-object", "disputed-key", "face-of-the-company"))
    ]
    selection = proposals.RecipeSelection.model_validate({"options": options})
    with pytest.raises(ValueError, match="configured for two"):
        proposals.prepare(tmp_path, selection, category_id="node_tech", design_id="rough", licenses=[])
    monkeypatch.setattr(catalog, "collection", lambda category: {"option_count": 3, "allow_shared": True})
    monkeypatch.setattr(proposals, "_validate_inputs", lambda row, values, root, approved: values)
    result = proposals.prepare(tmp_path, selection, category_id="node_tech", design_id="rough", licenses=[])
    assert list(proposals.specs(result)) == ["A", "B", "C"]


def test_binary_scope_and_guides(monkeypatch):
    from src.presentation.api.routers import agente

    job = {"category_path": "node_history/episode", "design": "binary"}
    monkeypatch.setattr(agente, "_own", lambda _: job)
    own = agente.list_thumbnail_recipes("job", scope="own")
    shared = agente.list_thumbnail_recipes("job", scope="shared")
    auto = agente.list_thumbnail_recipes("job")
    ids = [row["id"] for row in own["recipes"]]
    assert ids == ["binary-question", "binary-symbol", "binary-axis"]
    assert own["option_count"] == 3
    assert auto["recipes"] == own["recipes"] + shared["recipes"]
    for recipe_id, base_id in zip(ids, ["global-question", "moving-symbol", "campaign-axis"]):
        detail = agente.get_thumbnail_recipe("job", recipe_id)
        assert catalog.find(recipe_id)["base_id"] == detail["guide"]["origin"]["id"] == base_id
        assert set(detail["fields"]["images"]) == set(detail["fields"]["framing"]) == set(detail["guide"]["images"])
        assert set(detail["requires_alpha"]) == {
            "binary-symbol": {"symbol"}, "binary-axis": {"portrait"},
        }.get(recipe_id, set())
    job["design"] = "pelicula"
    sibling = agente.list_thumbnail_recipes("job", scope="own")
    assert sibling["option_count"] == 2
    assert not set(ids).intersection(row["id"] for row in sibling["recipes"])


def test_binary_selections_require_approved_media_and_keep_each_recording(tmp_path, monkeypatch):
    from src.core.explainer import thumbnails

    media = tmp_path / "assets/media"
    media.mkdir(parents=True)
    image = Image.new("RGBA", (320, 180))
    image.paste("white", (30, 20, 290, 160))
    image.save(media / "archive.png")
    options = []
    for letter, key in zip("ABC", ["binary-question", "binary-symbol", "binary-axis"]):
        sample = catalog.resolve(key)["inputs"]
        texts = {k: v for k, v in sample["texts"].items() if k not in {"brand", "channel"}}
        images = {k: "archive" for k in sample["images"]}
        options.append({"option": letter, "recipe_id": key, "inputs": {
            "texts": texts, "images": images, "framing": sample["framing"]}})
    selection = proposals.RecipeSelection.model_validate({"scope": "own", "options": options, "chosen": "C"})

    def prepare(value, licenses):
        return proposals.prepare(tmp_path, value, category_id="node_history", design_id="binary", licenses=licenses)

    approved = [{"id": "archive", "archivo": "archive.png"}]
    with pytest.raises(ValueError, match="approved episode image"):
        prepare(selection, [])
    with pytest.raises(ValueError, match="different recipe"):
        repeated = selection.options[0].model_copy(update={"option": "B"})
        prepare(selection.model_copy(update={"options": [selection.options[0], repeated]}), approved)
    prepared = prepare(selection, approved)
    package = SimpleNamespace(recipe_thumbnails=prepared)
    video = SimpleNamespace(path=tmp_path, category_path="node_history", design="binary")
    monkeypatch.setattr(thumbnails, "_package", lambda _: package)
    monkeypatch.setattr(static_thumbnails, "storage", lambda _: tmp_path / "covers")

    def render_png(recipe_id, inputs, paths):
        assert set(paths.values()) == {media / "archive.png"}
        stream = BytesIO()
        tone = {"binary-question": "black", "binary-symbol": "gray", "binary-axis": "white"}[recipe_id]
        Image.new("RGB", (160, 90), tone).save(stream, format="PNG")
        return stream.getvalue()

    monkeypatch.setattr("src.core.thumbnails.render.render_png", render_png)
    variants = thumbnails.youtube_specs(video)
    assert list(variants) == ["A", "B", "C"]
    assert all(item["intro_ref"] is None for item in variants.values())
    assert thumbnails.chosen_youtube_option(video, variants) == "C"
    previews = {key: static_thumbnails.jpeg(video, spec) for key, spec in variants.items()}
    assert len(set(previews.values())) == 3
    for option in variants:
        thumbnails.choose_youtube(video, option, variants)
        chosen = thumbnails.chosen_youtube_option(video, variants)
        assert chosen == option
        static_thumbnails.export(video, variants, chosen, tmp_path / option)
    for option, preview in previews.items():
        assert (tmp_path / option / "thumbnail.jpg").read_bytes() == preview
        assert (tmp_path / option / "thumbnail-16x9.jpg").read_bytes() == preview
