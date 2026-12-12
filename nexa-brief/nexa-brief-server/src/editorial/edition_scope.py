"""External editing for one locale or both Mandarin writing systems."""

from src.core.explainer.editions.checkpoints import digest
from src.core.explainer.editions import external_editorial, external_submission
from src.core.explainer.editions.io import read, safe
from src.core.explainer.editions.service import EditionError
from src.core.explainer.runtime import named_lock
from src.core.localization.mandarin import simplified

BOTH = "zh-both"
CHINESE = ("zh-CN", "zh-TW")
AVAILABLE = {"wait", "review", "ready"}


async def preflight(service, video_id, locale):
    if locale != BOTH:
        return await service.preflight(video_id, locale, external_editorial=True)
    checks = [await preflight(service, video_id, target) for target in CHINESE]
    pending = [check for check in checks if check["next_action"] not in AVAILABLE]
    issues = [{**issue, "field": check["locale"] + "." + issue["field"]}
              for check in checks for issue in check["issues"]]
    revisions = {check.get("source_revision") for check in checks}
    if len(revisions) > 1 and all(check["ready"] for check in checks):
        raise EditionError("El original cambió durante la comprobación. Vuelve a intentarlo.", 409)
    return {**checks[0], "locale": BOTH, "issues": issues, "ready": all(check["ready"] for check in checks),
            "next_action": "create" if pending else "ready", "editions": checks}


def _spoken(segments):
    return [(row["id"], simplified(row["text"].strip())) for row in segments]


def _saved_segments(service, video, check):
    if not check.get("job_id"):
        return None
    row = service.repository.job(check["job_id"])
    if row:
        output = safe(service._stage(video, row), "agent", "edition.output.json")
        if output.is_file():
            return read(output)["segments"]
    return None


async def _pair_context(service, video_id):
    check = await preflight(service, video_id, BOTH)
    if not check["ready"]:
        raise EditionError(check["issues"][0]["message"])
    editions, contexts, existing = {}, {}, {}
    for item in check["editions"]:
        target = item["locale"]
        video, _, _, edition = service._prepare(video_id, target)
        if edition.source_revision != check["source_revision"]:
            raise EditionError("El original cambió. Solicita un contexto actualizado.", 409)
        editions[target] = edition
        contexts[target], _ = external_editorial.editorial_context(video.path, edition)
        if item["next_action"] in AVAILABLE:
            segments = _saved_segments(service, video, item)
            if segments:
                existing[target] = segments
    pending = [item["locale"] for item in check["editions"] if item["next_action"] not in AVAILABLE]
    if pending and any(item["next_action"] == "wait" and item["locale"] not in existing
                       for item in check["editions"]):
        raise EditionError("Espera a que esté disponible el guion de la edición en curso.", 409)
    common = {}
    if len(pending) == 2:
        for key in ("attribution", "story", "output_schema", "flow"):
            if contexts[pending[0]][key] == contexts[pending[1]][key]:
                common[key] = contexts[pending[0]][key]
                for target in pending:
                    del contexts[target][key]
    return {
        "locale": BOTH,
        "source_revision": check["source_revision"],
        "source_hash": digest({target: ctx["source_hash"] for target, ctx in contexts.items()}),
        "requested_locales": pending,
        "instructions": (
            "Return a single JSON object containing an editions object keyed by requested locale. "
            "Provide a complete editorial output for each requested locale using its context and the common fields shared by both. "
            "Keep the spoken segments identical across editions after converting between writing systems. "
            "Use the existing spoken_segments when provided. Keep word choice, punctuation and segment IDs "
            "identical in the narration. Localize titles, thumbnails, on-screen text and publication copy for "
            "the respective audience. zh-CN uses simplified Chinese. zh-TW uses traditional Chinese for Taiwan. "
            "Include the Bilibili package only in the zh-CN output."
        ),
        "common": common,
        "spoken_segments": existing,
        "editions": {target: contexts[target] for target in pending},
    }, check, video.path, editions


async def context(service, video_id, locale):
    if locale == BOTH:
        result, _, _, _ = await _pair_context(service, video_id)
        return result
    video, _, _, edition = service._prepare(video_id, locale)
    result, _ = external_editorial.editorial_context(video.path, edition)
    return result


async def submit(service, video_id, locale, source_revision, source_hash, payload):
    if locale != BOTH:
        return await external_submission.submit_external(service, video_id, locale, source_revision, source_hash, payload, reuse_existing=True)
    async with named_lock("editorial-mandarin-" + digest(video_id)):
        current, check, production, editions = await _pair_context(service, video_id)
        if (source_revision, source_hash) != (current["source_revision"], current["source_hash"]):
            return {"accepted": False, "errors": {"source_revision": ["Solicita el contexto actualizado."]}}
        outputs = payload.get("editions")
        pending = current["requested_locales"]
        if (set(payload) != {"editions"} or not isinstance(outputs, dict)
                or set(outputs) - set(CHINESE) or set(pending) - set(outputs)):
            return {"accepted": False, "errors": {"editions": ["Entrega un paquete completo por edición solicitada."]}}

        checked, errors = {}, {}
        for target in pending:
            ctx = current["editions"][target]
            if not isinstance(outputs[target], dict):
                errors[target] = {"output": ["Entrega un objeto JSON para esta edición."]}
                continue
            output, issues = external_editorial.validate_external_output(production, editions[target], source_revision,
                                                      ctx["source_hash"], outputs[target])
            if issues:
                errors[target] = issues
            else:
                checked[target] = output.model_dump()
        if errors:
            return {"accepted": False, "errors": errors}
        spoken = [_spoken(out["segments"]) for out in checked.values()]
        spoken.extend(_spoken(segments) for segments in current["spoken_segments"].values())
        if len(spoken) > 1 and pending and any(segments != spoken[0] for segments in spoken[1:]):
            return {"accepted": False, "errors": {"segments": [
                "Mantén la misma locución en ambas escrituras. Adapta por separado los textos visibles.",
            ]}}
        results = [{"locale": item["locale"], "status": item["next_action"], "revision": item["revision"]}
                   for item in check["editions"] if item["locale"] not in checked]
        for target, output in checked.items():
            # The one-edition producer retains its own lock, validation and job recovery.
            result = await external_submission.submit_external(service, video_id, target, source_revision,
                                           current["editions"][target]["source_hash"], output, reuse_existing=True)
            if not result["accepted"]:
                return {"accepted": False, "errors": {target: result["errors"]}, "editions": results}
            results.append(result)
        return {"accepted": True, "locale": BOTH, "editions": results}
