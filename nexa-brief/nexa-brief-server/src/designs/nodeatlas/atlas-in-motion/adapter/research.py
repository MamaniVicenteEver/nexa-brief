"""Evidence ledger rules specific to Atlas in Motion."""

from __future__ import annotations

import re
from .config import _read_json


_FACT_ID = re.compile(r"^[A-Z][A-Z0-9_-]{0,15}$")


def validate_research(rec: dict, markdown: str, sources: list[dict]) -> list[dict]:
    minimum = max(6, int(float(rec.get("target_minutes") or 10) * 1.5))
    urls = [row.get("url", "") for row in sources if isinstance(row, dict)]
    found = _ledger_claim_ids(markdown, urls)
    if len(found) < minimum:
        return [{"campo": "markdown", "problema": f"include at least {minimum} distinct facts, each with an identifier and a submitted source link"}]
    return []


def _ledger_claim_ids(markdown: str, source_urls: list[str]) -> set[str]:
    urls = {url for url in source_urls if isinstance(url, str) and url}
    found = set()
    for line in markdown.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and _FACT_ID.fullmatch(cells[0]) and any(url in line for url in urls):
            found.add(cells[0])
    return found


def _available_claim_ids(root: Path) -> set[str]:
    markdown_path = root / "research.md"
    research = _read_json(root / "research.json", {})
    sources = research.get("sources", []) if isinstance(research, dict) else []
    if not markdown_path.is_file() or not isinstance(sources, list):
        return set()
    try:
        markdown = markdown_path.read_text(encoding="utf-8")
    except OSError:
        return set()
    urls = [row.get("url") for row in sources if isinstance(row, dict)]
    return _ledger_claim_ids(markdown, urls)
