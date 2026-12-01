"""Episode creation and shared engine selection for Atlas in Motion."""

from __future__ import annotations

from src.core.agente import flow
from src.core.agente.flow import StageError
from src.core.agente.flow import root_of
from .config import DESIGN, _read_json, _write_json


def _native():
    from src.core.explainer import native_production
    return native_production


def _service():
    return _native().service()


def styles() -> dict:
    """Lista estilos del contrato público vigente, sin una lista duplicada en el adaptador."""
    return _service().styles(DESIGN)


async def prepare_review(page) -> None:
    """Wait until the map engine has actually drawn after preloading its tiles."""
    await page.wait_for_function(
        "() => window.__tactico && Number.isFinite(window.__atlas.stats().renderMs)",
        timeout=180_000,
    )


async def create(producer, *, category, design, topic, description, minutes, short, character, style: str | None = None,
                 creation_key=None, request_digest=None):
    rec = await producer.submit(
        category_path=category,
        design=design,
        topic=topic,
        description=description,
        agent="claude",
        minutes=minutes,
        short_test=short,
        character_id=None,
        auto_record=False,
        not_before=flow.FAR_FUTURE,
        estilo=style,
        **flow.creation_options(creation_key, request_digest),
    )
    try:
        rec = await flow.open_record(producer, rec)
        root = root_of(producer, rec)
        native = _native()
        native.scaffold(rec, root)
        producer._prepare_video(rec, root)
        _sync_narrative_config(root, rec)
        _check_engine_entry(root, native)
    except Exception:
        await producer._update(rec["production_id"], state="failed", error="Could not prepare the Atlas design")
        raise
    return rec


def _sync_narrative_config(root: Path, rec: dict) -> None:
    path = root / "assets/config.json"
    config = _read_json(path, {})
    cases = config.get("configs")
    if not isinstance(cases, list) or len(cases) != 1 or not isinstance(cases[0], dict):
        raise StageError([{"campo": "configuracion", "problema": "the initial design configuration is invalid"}])
    narrative_id = rec.get("narrative_id")
    if narrative_id:
        cases[0]["narrative_id"] = narrative_id
    else:
        cases[0].pop("narrative_id", None)
    _write_json(path, config)


def _check_engine_entry(root: Path, native) -> None:
    """Asegura que el episodio invoque el motor compartido antes de aceptar el pedido."""
    try:
        native.validate_atlas_episode_runtime(root)
    except Exception as exc:
        raise StageError([{"campo": "diseño", "problema": "the entry does not point to the shared Atlas engine"}]) from exc
