"""Structured research rules specific to Atlas Cinemático."""

from __future__ import annotations

import re
from pathlib import Path

from src.core.agente.flow import StageError

from .config import _read_json


_FACT_ID = re.compile(r"^fact-[a-z0-9][a-z0-9-]{0,39}$")


_FACT_VALUE = re.compile(r"^-?(?:0|[1-9]\d*)(?:\.\d+)?$")


_URL = re.compile(r"https?://[^\s|)>]+", re.IGNORECASE)


def validate_research(rec: dict, markdown: str, sources: list[dict]) -> list[dict]:
    urls = {source["url"] for source in sources}
    facts = _fact_rows(markdown, urls)
    minimum = max(8, int(float(rec.get("target_minutes") or 5) * 2))
    if len(facts) < minimum:
        return [{"campo": "markdown", "problema": f"include at least {minimum} facts with an explicit value or —, unit, year or period, scope, source and a fact-... ID"}]
    return []


def _fact_rows(markdown: str, source_urls: set[str]) -> list[dict]:
    rows = []
    for line in markdown.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 7 or not _FACT_ID.fullmatch(cells[0]):
            continue
        raw_value = cells[2]
        if raw_value == "—":
            value = None
        elif _FACT_VALUE.fullmatch(raw_value):
            value = int(raw_value) if "." not in raw_value else float(raw_value)
        else:
            continue
        urls = [url.rstrip(".,;]") for url in _URL.findall(cells[6])]
        source_url = next((url for url in urls if url in source_urls), None)
        if not source_url or not cells[1] or not cells[3] or not cells[4] or not cells[5]:
            continue
        rows.append({"id": cells[0], "claim": cells[1], "value": value, "unit": cells[3],
                     "year": cells[4], "scope": cells[5], "url": source_url})
    return rows


def _validated_research(root: Path) -> tuple[dict, list[dict]]:
    research_path = root / "research.json"
    research = _read_json(research_path, {})
    sources = research.get("sources", []) if isinstance(research, dict) else []
    url_ids, sources_out = {}, []
    for index, source in enumerate(sources, 1):
        url = source.get("url")
        if not isinstance(url, str):
            continue
        source_id = f"source-{index:02d}"
        url_ids[url] = source_id
        sources_out.append({**source, "id": source_id})
    markdown = (root / "research.md").read_text(encoding="utf-8")
    fact_rows = _fact_rows(markdown, set(url_ids))
    facts = [{"id": row["id"], "claim": row["claim"], "value": row["value"], "unit": row["unit"],
              "year": row["year"], "scope": row["scope"],
              "sourceIds": [url_ids[row["url"]]]} for row in fact_rows]
    if len(facts) != len(fact_rows) or len({row["id"] for row in facts}) != len(facts):
        raise StageError([{"campo": "investigacion", "problema": "fact-... IDs must be unique and link to a submitted source"}])
    return {"sources": sources_out, "facts": facts}, facts
