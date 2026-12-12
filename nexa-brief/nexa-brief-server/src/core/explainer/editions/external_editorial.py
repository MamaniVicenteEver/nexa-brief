"""Prepare and validate the editorial contract for an external MCP agent."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from pydantic import ValidationError

from src.core.agent.registry import localization_dir
from src.core.editions.formats import DEFINITIONS_DIR
from src.core.explainer.publishing.store import load_package
from src.core.localization.output import EditionOutput
from .agent import PROMPTS, editorial_strategy
from .application import normalize_output, validate_output
from .extraction import extract
from .io import active_config, read
from .research_context import public_text
from .attribution import append_attribution, represented


def editorial_context(production: Path, edition):
    """Return the existing audited inputs without host paths or media files."""
    identity = {"texts": {"outro": active_config(production).get("outro", {})}}
    source = extract(production, edition, source_identity=identity)
    source.story["packaging_required"] = True
    definition = localization_dir(DEFINITIONS_DIR.parents[1], edition.design_id)
    package = load_package(production)
    attribution = {
        "sources": [public_text(x, limit=1000) for x in package.sources] if package else [],
        "credits": [public_text(x, limit=1000) for x in package.credits] if package else [],
    }
    market = {
        "market": edition.locale,
        "persona_id": edition.persona_id,
        "status": edition.identity_status,
        "voice": edition.voice.model_dump(include={"direction", "target_wpm"}),
        "channel": edition.channel.model_dump(),
        "expression": edition.expression.model_dump(by_alias=True),
        "texts": {"outro": edition.outro.model_dump(include={"thanks", "cta", "support", "channel", "handle"})},
    }
    return {
        "locale": edition.locale,
        "source_revision": edition.source_revision,
        "source_hash": source.table.content_hash,
        "instructions": {
            "lead": (PROMPTS / "lead.md").read_text(encoding="utf-8"),
            "design": (definition / "agents/edition.md").read_text(encoding="utf-8"),
            "skill": (definition / "SKILL.md").read_text(encoding="utf-8") if (definition / "SKILL.md").is_file() else "",
            "task": (PROMPTS / "task.md").read_text(encoding="utf-8"),
            "external_delivery": ("The named files in the following guidance correspond to fields in this response, not server paths. Return the complete JSON through v2_submit_language_edition. Retain original source URLs, authors and licenses for any attribution you cite. The host appends any missing authoritative source and credit lines to the YouTube description. Do not access server files or execute an agent on the server."
                                  + (" For zh-CN, also supply publish.bilibili with a native title, description, category label and search tags. The host adds the preserved credits and AI declaration to the Bilibili package." if edition.locale == "zh-CN" else
                                     " For zh-TW, use Traditional Chinese for Taiwan in the narration, captions and visible text. Prepare YouTube metadata in Traditional Chinese." if edition.locale == "zh-TW" else "")),
        },
        "attribution": attribution,
        "strings": source.table.model_dump(),
        "story": source.story,
        "identity": {"persona": edition.persona.model_dump(by_alias=True), "market": market},
        "strategies": {k: editorial_strategy(v["effective"], edition.design_id)
                       for k, v in edition.resolved_strategies.items()},
        "flow": read(definition / "flow.json") if (definition / "flow.json").is_file() else {},
        "output_schema": read(PROMPTS / "output.schema.json"),
    }, source


def validate_external_output(production: Path, edition, source_revision: str, source_hash: str, payload: dict):
    """Validate the same edition output and source revision used by the host."""
    context, source = editorial_context(production, edition)
    if (source_revision != context["source_revision"] or source_hash != context["source_hash"]):
        return None, {"source_revision": ["The original changed; retrieve the editorial context again."]}
    try:
        output = EditionOutput.model_validate(normalize_output(deepcopy(payload), source))
    except ValidationError as exc:
        errors = {}
        for issue in exc.errors(include_input=False, include_context=False, include_url=False):
            field = ".".join(map(str, issue["loc"])) or "output"
            errors.setdefault(field, []).append(issue["msg"])
        return None, errors
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        return None, {"output": ["The output does not match the edition schema."]}
    attribution = context["attribution"]
    description = append_attribution(output.publish.youtube.description, SimpleNamespace(**attribution), edition.locale)
    output.publish.youtube.description = description
    errors = validate_output(source, output, edition)
    for kind, entries in attribution.items():
        if any(not represented(entry, description, credit=kind == "credits") for entry in entries if entry):
            errors.setdefault("publish.youtube.description", []).append(
                f"Include all original {kind} with their URLs, authors and licenses in the adapted description.")
    return (output if not errors else None), errors


def normalize_shared_mandarin_speech(context: dict, proposal: dict) -> dict:
    """Keep the Mandarin master's speech in both scripts while preserving regional copy."""
    from src.core.localization.mandarin import traditional

    if set(context.get("requested_locales", [])) != {"zh-CN", "zh-TW"}:
        return proposal
    try:
        master = EditionOutput.model_validate(proposal["editions"]["zh-CN"])
        regional = EditionOutput.model_validate(proposal["editions"]["zh-TW"])
    except (ValidationError, TypeError, KeyError):
        return proposal
    if [segment.id for segment in master.segments] != [segment.id for segment in regional.segments]:
        return proposal
    for source, target in zip(master.segments, regional.segments, strict=True):
        target.text = traditional(source.text)
    regional.cues = {
        key: cue.model_copy(update={"target_phrase": traditional(cue.target_phrase)})
        for key, cue in master.cues.items()
    }
    entries = context["editions"]["zh-TW"]["strings"]["entries"]
    for key, entry in entries.items():
        if (entry.get("substring_of") or "").startswith("seg.") and key in master.strings:
            regional.strings[key] = traditional(master.strings[key])
    return {**proposal, "editions": {**proposal["editions"], "zh-TW": regional.model_dump()}}
