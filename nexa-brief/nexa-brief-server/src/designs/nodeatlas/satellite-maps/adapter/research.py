"""Satellite maps research responsibilities."""

from __future__ import annotations

import re

from .config import design_flow


def research_limits() -> dict:
    return design_flow().research_limits

def validate_research(rec: dict, markdown: str, sources: list[dict]) -> list[dict]:
    """Exige una tabla de hechos con referencias a las fuentes que se entregan."""
    urls = [source["url"] for source in sources]
    facts = set()
    for line in markdown.splitlines():
        match = re.match(r"^\|\s*(\d+)\s*\|", line)
        if match and any(url in line for url in urls):
            facts.add(match.group(1))
    if len(facts) < 8:
        return [{"campo": "markdown", "problema": "include at least 8 numbered facts linked to the submitted sources"}]
    return []
