"""Revisión final del modo asistente: cuadros sin tapados y paso siguiente según el diseño.

Usa una copia temporal del video y un productor falso: no toca videos reales ni gasta voz.
"""
from __future__ import annotations

import asyncio
import io
import json
from pathlib import Path

import pytest
from PIL import Image

from src.core import content_registry
from src.core.agente import flow, review
from src.core.agente.designs import noticiero


def _png() -> bytes:
    buf = io.BytesIO()
    image = Image.new("RGB", (8, 8), (20, 20, 20))
    image.paste((220, 220, 220), (0, 0, 4, 4))
    image.save(buf, "PNG")
    return buf.getvalue()


class _FakeProducer:
    def __init__(self, base: Path, rec: dict):
        self.base, self.rec = base, rec

    def get(self, production_id: str) -> dict:
        return dict(self.rec)

    def _root(self, rec: dict) -> Path:
        return self.base

    async def _update(self, production_id: str, **fields) -> None:
        self.rec.update(fields)


def _video(tmp_path: Path, design: str = noticiero.DESIGN):
    base = tmp_path / "productions"
    root = base / "vid1"
    root.mkdir(parents=True)
    (root / "manifest.json").write_text(json.dumps({"status": "en revision", "duration_seconds": 139.9, "quality_issues": []}))
    rec = {"production_id": "p1", "video_id": "vid1", "design": design, "category_path": "node_atlas/x", "state": "incomplete"}
    return _FakeProducer(base, rec), root


@pytest.fixture
def stubs(monkeypatch):
    async def no_index(*args, **kwargs):
        return None

    monkeypatch.setattr(content_registry, "index_production_assets", no_index)


def test_noticiero_review_passes_the_video_to_the_publication_stage(tmp_path, monkeypatch, stubs):
    async def clean(root, times, prepare=None, *, strict=False, orientation="16x9", selector="#stage canvas"):
        assert strict and orientation in {"16x9", "9x16"} and selector == "#stage canvas"
        return {time: _png() for time in times}, []

    monkeypatch.setattr(review, "inspect_video", clean)
    producer, root = _video(tmp_path)
    asyncio.run(review.review_production(producer, "p1"))

    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["status"] == "en publicacion"
    assert manifest["quality_issues"] == []
    assert (root / "assets" / "thumbnails" / "poster.jpg").is_file()
    assert producer.rec["agente_stage"] == "publicacion" and producer.rec["agente_wait"] == "input"
    assert producer.rec["agente_post"] == "done"
    assert flow.public_status(producer.rec)["siguiente"] == "entregar_publicacion"


def test_final_review_fails_with_a_reason_when_something_covers_the_text(tmp_path, monkeypatch, stubs):
    async def covered(root, times, prepare=None, *, strict=False, orientation="16x9", selector="#stage canvas"):
        assert strict and orientation in {"16x9", "9x16"} and selector == "#stage canvas"
        return {time: _png() for time in times}, [6.0]

    monkeypatch.setattr(review, "inspect_video", covered)
    producer, root = _video(tmp_path)
    asyncio.run(review.review_production(producer, "p1"))

    assert producer.rec["agente_post"] == "failed" and producer.rec["state"] == "failed"
    assert "obscures" in producer.rec["agente_msg"]
    assert json.loads((root / "manifest.json").read_text())["status"] == "en revision"
    status = flow.public_status(producer.rec)
    assert status["estado"] == "failed" and status["siguiente"] == "reintentar_trabajo"


def test_designs_without_publication_stage_become_ready(tmp_path, monkeypatch, stubs):
    async def clean(root, times, prepare=None):
        return {6.0: _png()}, []

    monkeypatch.setattr(review, "inspect_video", clean)
    producer, root = _video(tmp_path, design="cara-a-cara")
    asyncio.run(review.review_production(producer, "p1"))

    assert json.loads((root / "manifest.json").read_text())["status"] == "listo"
    assert producer.rec["state"] == "ready" and producer.rec["agente_post"] == "done"
    assert not (root / "assets" / "thumbnails" / "poster.jpg").exists()
