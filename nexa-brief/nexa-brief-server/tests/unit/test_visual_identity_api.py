"""Acceptance tests for the public visual identity catalogue.

Requests use the isolated ASGI client; no running service or real profile is needed.
"""


import json

import pytest

from src.core.visual_identity.service import Options, VisualIdentity

BASE = "/api/v1/visual-identity/categories"


def ids(items):
    return {item["id"] for item in items}


async def get_json(client, path, **kwargs):
    response = await client.get(path, **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def contains_key(value, key):
    if isinstance(value, dict):
        return key in value or any(contains_key(child, key) for child in value.values())
    if isinstance(value, list):
        return any(contains_key(child, key) for child in value)
    return False


@pytest.mark.asyncio
async def test_catalogue_and_category_agree_including_all_declared_templates(api_client):
    listing = await get_json(api_client, BASE + "/")
    assert await get_json(api_client, BASE) == listing
    categories = listing["categorias"]
    assert len(ids(categories)) == len(categories)
    assert {"node_tech", "node_atlas", "node_politics", "node_economy", "node_motion"} <= ids(categories)
    for summary in categories:
        category = await get_json(api_client, f"{BASE}/{summary['id']}")
        assert category["categoria"]["id"] == summary["id"]
        assert ids(summary["plantillas"]) == ids(category["plantillas"])
        assert len(ids(category["plantillas"])) == len(category["plantillas"])

    tech = await get_json(api_client, f"{BASE}/node_tech")
    assert {"rough", "image-nodetech-rough"} <= ids(tech["plantillas"])
    motion = await get_json(api_client, f"{BASE}/node_motion")
    assert {"promo-editorial", "lyrics-neon"} <= ids(motion["plantillas"])


@pytest.mark.asyncio
async def test_repeated_and_csv_filters_expand_requested_template_details(api_client):
    expected = {"node_tech", "node_atlas"}
    repeated = await get_json(api_client, BASE, params=[("categorias", "node_tech"), ("categorias", "node_atlas")])
    csv = await get_json(api_client, BASE, params={"categorias": "node_tech,node_atlas"})
    assert ids(repeated["categorias"]) == ids(csv["categorias"]) == expected

    path = f"{BASE}/node_tech"
    repeated = await get_json(api_client, path, params=[("plantillas", "rough"), ("plantillas", "image-nodetech-rough")])
    csv = await get_json(api_client, path, params={"plantillas": "rough,image-nodetech-rough"})
    for result in (repeated, csv):
        templates = result["plantillas"]
        # Filtering by template requests full details, not just summary records.
        assert {item["plantilla"]["id"] for item in templates} == {"rough", "image-nodetech-rough"}
        assert all("disenos" in item for item in templates)


@pytest.mark.asyncio
async def test_shared_titanes_has_one_canonical_owner(api_client):
    owner = await get_json(api_client, f"{BASE}/node_politics/titanes")
    reference = await get_json(api_client, f"{BASE}/node_economy/titanes")
    assert owner["plantilla"]["id"] == reference["plantilla"]["id"] == "titanes"
    assert owner["plantilla"]["relacion"] == "propia"
    assert reference["plantilla"]["relacion"] == "referencia"
    assert owner["url_canonica"] == reference["url_canonica"] == f"{BASE}/node_politics/titanes"
    for category, relation in (("node_politics", "propia"), ("node_economy", "referencia")):
        listing = await get_json(api_client, f"{BASE}/{category}")
        item = next(item for item in listing["plantillas"] if item["id"] == "titanes")
        assert item["relacion"] == relation
        assert item["url_canonica"] == owner["url_canonica"]


@pytest.mark.parametrize(
    ("category", "template", "styles", "default"),
    [
        ("node_atlas", "atlas-en-movimiento", {"v4-atlas", "v2-mando", "v3-cine", "clasico"}, "v4-atlas"),
        ("node_atlas", "mapas-satelitales", {"dynamic", "documentary"}, "dynamic"),
        ("node_tech", "rough", {"rough"}, "rough"),
    ],
)
@pytest.mark.asyncio
async def test_design_styles_and_default(api_client, category, template, styles, default):
    result = await get_json(api_client, f"{BASE}/{category}/{template}")
    assert result["plantilla"]["id"] == template
    assert ids(result["disenos"]) == styles
    assert result["diseno_predeterminado"]["id"] == default


@pytest.mark.asyncio
async def test_components_are_opt_in_and_apply_style_and_format(api_client):
    path = f"{BASE}/node_atlas/atlas-en-movimiento"
    for params in ({}, {"componentes": "false"}):
        result = await get_json(api_client, path, params=params)
        assert "componentes" not in result
    result = await get_json(api_client, path, params={"componentes": "true", "diseno": "v3-cine", "formato": "16:9"})
    assert isinstance(result["componentes"], list)
    assert result["componentes"]
    assert result["componentes_diseno_id"] == "v3-cine"


@pytest.mark.asyncio
async def test_rough_banner_recipe_contains_safe_area(api_client):
    result = await get_json(api_client, f"{BASE}/node_tech/rough", params={"pieza": "banner", "plataforma": "youtube", "variante": "v4"})
    assert result["piezas"]
    assert contains_key(result["piezas"], "zona_segura")
    accent = result["disenos"][0]["identidad"]["paleta"]["acento"]
    attributes = result["piezas"][0]["atributos"]
    assert {attributes[key] for key in ("accent", "box-bg", "tag-bg", "line-color")} == {accent}


@pytest.mark.asyncio
async def test_rough_thumbnail_recipe_uses_current_shared_configuration(api_client):
    result = await get_json(api_client, f"{BASE}/node_tech/rough", params={"pieza": "thumbnail", "plataforma": "youtube"})
    thumbnail = result["piezas"][0]
    accent = result["disenos"][0]["identidad"]["paleta"]["acento"]
    assert thumbnail["tipo"] == "thumbnail"
    assert set(thumbnail["variantes"]) == {"A", "B", "C"}
    assert all(row["layout"]["colors"]["accent"] == accent for row in thumbnail["variantes"].values())


@pytest.mark.asyncio
async def test_all_catalogue_details_expose_identity_without_loading_components(api_client, monkeypatch):
    def unexpected(*_args):
        pytest.fail("The visual identity catalogue requested components without opting in")

    monkeypatch.setattr(VisualIdentity, "_components", unexpected)
    result = await get_json(api_client, BASE, params={"detalle": "true"})
    details = [row for category in result["categorias"] for row in category["plantillas"]]
    assert any(row["plantilla"]["id"] == "lyrics-neon" for row in details)
    assert all(row["disenos"] and row["plantilla"]["puntos_clave"] for row in details)
    assert not contains_key(result, "componentes")


@pytest.mark.parametrize("path", ["/missing", "/node_tech/missing", "/missing/rough", "/node_atlas/rough"])
@pytest.mark.asyncio
async def test_unknown_or_unrelated_resources_return_404(api_client, path):
    assert (await api_client.get(BASE + path)).status_code == 404


def test_discovery_reads_new_presets_and_changes_to_their_single_source(tmp_path):
    templates = tmp_path / "src/templates"
    templates.mkdir(parents=True)
    niches = tmp_path / "niches.json"
    package = tmp_path / "src/designs/nodeatlas/carto"
    styles = package / "visual/estilos"
    styles.mkdir(parents=True)

    def save(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    save(niches, {"categories": {"node_atlas": {"display_name": "NodeAtlas", "folder": "nodeatlas"}}})
    save(package / "design.json", {
        "id": "carto", "name": "Cartografía", "agent_category_id": "node_atlas",
        "visual_styles": {"index": "designs/nodeatlas/carto/visual/estilos/index.json"},
    })
    index = {"default": "tinta", "estilos": [{"id": "tinta"}]}
    ink = {"id": "tinta", "nombre": "Tinta", "colores": {"acento": "#113355"},
           "formatos_compatibles": ["escritorio"]}
    save(styles / "index.json", index)
    save(styles / "tinta.json", ink)

    service = VisualIdentity(templates, niches)
    assert ids(service.category("node_atlas", [], False, Options())["plantillas"]) == {"carto"}
    original = service.template("node_atlas", "carto", Options())
    assert ids(original["disenos"]) == {"tinta"}

    ink["colores"]["acento"] = "#446688"
    index["estilos"].append({"id": "papel"})
    save(styles / "index.json", index)
    save(styles / "tinta.json", ink)
    save(styles / "papel.json", {"id": "papel", "nombre": "Papel", "colores": {"tinta": "#111111"}})

    current = VisualIdentity(templates, niches).template("node_atlas", "carto", Options())
    by_id = {design["id"]: design for design in current["disenos"]}
    assert set(by_id) == {"tinta", "papel"}
    assert by_id["papel"]["nombre"] == "Papel"
    assert by_id["tinta"]["identidad"]["paleta"]["acento"] == "#446688"
    assert by_id["tinta"]["formatos"] == ["16:9"]
    assert current["diseno_predeterminado"]["id"] == "tinta"
    assert current["revision"] != original["revision"]
