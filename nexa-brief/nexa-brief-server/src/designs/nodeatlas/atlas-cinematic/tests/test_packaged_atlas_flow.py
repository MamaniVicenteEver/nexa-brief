"""Production and editorial regressions for the first packaged design."""

import pytest

from src.config.settings import settings
from src.core.agent.orchestrator import load_flow
from src.core.agent.prompt_loader import load_prompt
from src.core.agent.registry import DesignPackage, definition_file, definition_ids, packages
from src.core.agente import designs, flow
from src.core.explainer.publishing import strategies

DESIGN = "atlas-cinematico"


def test_packaged_atlas_keeps_public_id_and_orders_inputs():
    package = packages(settings.templates_dir)[DESIGN]
    assert definition_ids(settings.templates_dir).count(DESIGN) == 1
    assert definition_file(settings.templates_dir, DESIGN, catalog=True) == package.root / "showcase/catalog.json"
    assert designs.for_design(DESIGN) is package.load_adapter()

    manifest = load_flow(package)
    sequence = ["investigacion", "guion", "medios", "escenas", "publicacion", "listo"]
    assert [flow.next_input({"design": DESIGN}, stage, "legacy") for stage in sequence[:-1]] == sequence[1:]
    assert set(manifest.review_formats) == {"16x9", "9x16"}


def test_optional_publication_prompt_and_explicit_path_errors(tmp_path):
    package = DesignPackage(tmp_path, {"id": DESIGN})
    step = load_flow(packages(settings.templates_dir)[DESIGN]).step("publicacion")
    default = tmp_path / "default.md"
    default.write_text("global guidance")
    assert load_prompt(package, step, publication_default=default) == "global guidance"

    own = package.flow_dir / "prompts/publication.md"
    own.parent.mkdir(parents=True)
    own.write_text("design guidance")
    assert load_prompt(package, step, publication_default=default) == "design guidance"

    explicit = step.model_copy(update={"prompt": "missing.md"})
    with pytest.raises(FileNotFoundError):
        load_prompt(package, explicit, publication_default=default)
    with pytest.raises(ValueError):
        load_prompt(package, step.model_copy(update={"prompt": "../default.md"}))


def test_atlas_publication_rules_stay_frozen_after_selection_changes(tmp_path, monkeypatch):
    assert strategies.title_strategy_for("node_actualidad").id == "title_noticia_neutral_v1"
    selected = strategies.resolve_publication_rules(
        tmp_path, "node_atlas", DESIGN, freeze=True,
    )
    assert selected.title.id == "title_alarmista_v1"

    def unexpected_resolution(*args, **kwargs):
        pytest.fail("An existing job must use its saved editorial rules")

    monkeypatch.setattr(strategies, "resolve_editorial_rules", unexpected_resolution)
    resumed = strategies.resolve_publication_rules(
        tmp_path, "node_atlas", DESIGN,
        overrides={"title": "title_noticia_neutral_v1"}, freeze=True,
    )
    assert resumed.title == selected.title
    assert resumed.ids() == selected.ids()
