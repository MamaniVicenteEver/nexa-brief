import json
from pathlib import Path

import pytest

from src.core.agent.registry import definition_file
from src.adapters.showcase.legacy_bundle_validation import assert_legacy_bundle_equivalent
from src.core.showcase.ports import ShowcaseConflict, ShowcaseInvalid

TEMPLATES = Path(__file__).resolve().parents[2] / "src/templates"
SHARED = TEMPLATES / "_tools/design-definitions"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.mark.parametrize("ident", ["vida-en-escena", "cara-a-cara", "atlas-cinematico", "atlas-en-movimiento"])
def test_registered_legacy_bundle_matches_shared_metadata(tmp_path, ident):
    # Build just a synthetic two-file bundle from the registered contracts.
    # No historical episode, profile data, or shared engine is copied.
    definition = json.loads(definition_file(TEMPLATES, ident).read_text())
    catalog = json.loads(definition_file(TEMPLATES, ident, catalog=True).read_text())
    fields = {"schema_version", "id", "name", "category", "state", "family", "engine_id",
              "description", "revision", "preview_url", "episodes", "promotable",
              "promote_blocker", "source_type", "source_key", "definition_source"}
    manifest = {key: value for key, value in definition.items() if key in fields}
    row = {"id": ident, "category": manifest["category"], "state": "produccion"}
    manifest["state"] = row["state"]
    if "1" in definition.get("legacy_revisions", []):
        manifest["revision"] = catalog["revision"] = "1"
    bundle = tmp_path / "designs" / row["category"] / ident
    write(bundle / "design.json", manifest)
    write(bundle / "catalog.json", catalog)
    assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
    first = next(entry for entry in catalog["entries"] if entry["preview_url"])
    first["preview_url"] = first["preview_url"].replace("/files/sandbox/", "/files/bundled/sandbox/", 1)
    write(bundle / "catalog.json", catalog)
    assert_legacy_bundle_equivalent(tmp_path, row, SHARED)


def test_legacy_vida_exact_unavailable_notice_is_accepted_but_custom_text_is_not(tmp_path):
    ident = "vida-en-escena"
    definition = json.loads(definition_file(TEMPLATES, ident).read_text())
    catalog = json.loads(definition_file(TEMPLATES, ident, catalog=True).read_text())
    fields = {"schema_version", "id", "name", "category", "state", "family", "engine_id",
              "description", "revision", "preview_url", "episodes", "definition_source"}
    manifest = {key: value for key, value in definition.items() if key in fields}
    manifest["state"] = "prueba"
    manifest["description"] += " Episodios aún no disponibles en este perfil."
    row = {"id": ident, "category": manifest["category"], "state": "prueba"}
    bundle = tmp_path / "sandbox/designs" / row["category"] / ident
    write(bundle / "design.json", manifest)
    write(bundle / "catalog.json", catalog)
    assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
    manifest["description"] += " Personalizado"
    write(bundle / "design.json", manifest)
    with pytest.raises(ShowcaseConflict, match="description"):
        assert_legacy_bundle_equivalent(tmp_path, row, SHARED)


def test_semantic_override_and_unregistered_design_are_rejected_without_content(tmp_path):
    ident = "vida-en-escena"
    row = {"id": ident, "category": "nodeaction", "state": "prueba"}
    shared = SHARED / ident
    manifest = json.loads((shared / "design.json").read_text())
    manifest.pop("legacy_revisions", None)
    catalog = json.loads((shared / "catalog.json").read_text())
    bundle = tmp_path / "sandbox/designs" / row["category"] / ident
    write(bundle / "design.json", manifest)
    altered = dict(manifest, description="PRIVATE-CUSTOM-DESCRIPTION")
    write(bundle / "design.json", altered)
    write(bundle / "catalog.json", catalog)
    with pytest.raises(ShowcaseConflict, match=r"vida-en-escena.*description") as error:
        assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
    assert "PRIVATE-CUSTOM-DESCRIPTION" not in str(error.value)
    write(bundle / "design.json", manifest)
    original_revision = manifest["revision"]
    manifest["revision"] = catalog["revision"] = "unknown-revision"
    write(bundle / "design.json", manifest)
    write(bundle / "catalog.json", catalog)
    with pytest.raises(ShowcaseConflict, match=r"vida-en-escena.*revision"):
        assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
    manifest["revision"] = catalog["revision"] = original_revision
    write(bundle / "design.json", manifest)
    catalog["entries"][0]["params"]["sensitive_field"] = {"default": "PRIVATE-TEST-VALUE"}
    write(bundle / "catalog.json", catalog)
    with pytest.raises(ShowcaseConflict, match=r"vida-en-escena.*params") as error:
        assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
    assert "PRIVATE-TEST-VALUE" not in str(error.value)
    with pytest.raises(ShowcaseConflict, match="falta bundle o definición"):
        assert_legacy_bundle_equivalent(
            tmp_path, {"id": "new-custom", "category": "nodeaction", "state": "prueba"}, SHARED
        )


def test_symlink_and_empty_catalog_are_rejected(tmp_path):
    ident = "vida-en-escena"
    row = {"id": ident, "category": "nodeaction", "state": "prueba"}
    bundle = tmp_path / "sandbox/designs/nodeaction" / ident
    bundle.mkdir(parents=True)
    (bundle / "design.json").symlink_to(SHARED / ident / "design.json")
    write(bundle / "catalog.json", {"design_id": ident, "schema_version": 1, "entries": []})
    with pytest.raises(ShowcaseInvalid):
        assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
    (bundle / "design.json").unlink()
    manifest = json.loads((SHARED / ident / "design.json").read_text())
    manifest.pop("legacy_revisions", None)
    write(bundle / "design.json", manifest)
    write(
        bundle / "catalog.json",
        {"design_id": ident, "schema_version": 1, "revision": manifest["revision"], "entries": []},
    )
    with pytest.raises(ShowcaseConflict, match="catálogo vacío"):
        assert_legacy_bundle_equivalent(tmp_path, row, SHARED)
