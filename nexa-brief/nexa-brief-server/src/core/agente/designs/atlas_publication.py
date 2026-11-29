"""Paquete v2 compartido por los diseños Atlas que usan miniaturas nativas."""
from __future__ import annotations

from pathlib import Path

from src.core.agente import flow, publication
from src.core.agente.flow import StageError


def _category(rec: dict) -> str:
    return rec['category_path'].split('/', 1)[0]


def _segments(root: Path) -> list[dict]:
    rows = flow.transcript_hint(root, text_chars=140)
    if not rows:
        raise StageError([{'campo': 'publicacion', 'problema': 'the script transcript is missing'}])
    return rows


def brief(rec: dict, root: Path | None) -> dict:
    if root is None:
        raise StageError([{'campo': 'job', 'problema': 'the video folder is missing'}], 'ERR_WRONG_STAGE')
    segments = [{**row, 'segmento': f's{i:02d}'} for i, row in enumerate(_segments(root), start=1)]
    context = publication.publication_context(root, design_id=rec['design'], category=_category(rec),
                                             example_payload=publication.publication_example(), segments=segments)
    return {'etapa': 'publicacion',
            'instrucciones': 'Prepare titles, thumbnails, description, tags and a pinned comment according to the rules and media in this context. The server adds times, sources and credits. Chapters must start at script segments. The example shows the structure, not facts for the video.',
            'limites': context}


async def deliver(producer, rec: dict, body: dict) -> dict:
    root = flow.root_of(producer, rec)
    segments = _segments(root)
    manifest = publication._read_json(root / 'manifest.json', {})
    starts = {row['segmento']: row['inicio_s'] for row in segments}
    starts.update({f's{i:02d}': row['inicio_s'] for i, row in enumerate(segments, start=1)})
    return await publication.deliver(
        producer, rec, root, body, category=_category(rec), design_id=rec['design'],
        segment_starts=starts,
        duration=float(manifest.get('duration_seconds') or 0) or None,
        research=publication._read_json(root / 'research.json', {}).get('sources', []),
        licenses=publication._read_json(root / 'licencias.json', {}).get('medios', []))
