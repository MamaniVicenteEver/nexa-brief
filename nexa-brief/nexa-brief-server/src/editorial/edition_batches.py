"""Durable preparation of the editions a design declares for one source revision."""

from src.core.data import collection
from src.schedule.adapters.storage import episodes
from src.core.explainer.runtime import named_lock
from src.editorial import edition_scope, requests


async def default_agent():
    """Use an enabled subscription executor for autonomous editorial work."""
    from src.editorial.executor import editorial_capabilities, executor_path
    from src.schedule.execution import ExecutorUnavailable

    if executor_path():
        for agent in (await editorial_capabilities())["agents"]:
            if agent["available"] and agent["models"] and agent["reasoning_efforts"]:
                efforts = agent["reasoning_efforts"]
                return requests.AgentOptions(provider=agent["provider"], model=agent["models"][0],
                                             effort="high" if "high" in efforts else efforts[0])
    raise ExecutorUnavailable("El ejecutor editorial compartido no está disponible.")


def find(video_id, source_revision=None):
    rows = requests.batches().list({"kind": "edition_batch", "video_id": video_id})
    return next((row for row in reversed(rows)
                 if source_revision is None or row.get("source_revision") in {source_revision, None}), None)


def status(row, *, external=False):
    if row is None:
        return None
    view = {key: row[key] for key in ("id", "kind", "state", "stage", "source_revision", "editions", "error") if key in row}
    if external:
        view.pop("error", None)
        view["editions"] = [{k: item[k] for k in ("locale", "state", "revision") if k in item}
                            for item in view["editions"]]
    return view


async def create(service, video_id, actor, agent, *, production_id=None, workflow_id=None):
    from src.core.explainer.editions.service import EditionError

    revision = None if production_id or workflow_id else service.source_revision(video_id)
    if revision and not service.supported_locales(video_id):
        raise EditionError("Este diseño aún no tiene ediciones compatibles.")
    async with named_lock("edition-batches-" + requests.digest(video_id or workflow_id)):
        key = requests.digest(["edition-batch", video_id, revision or production_id or workflow_id])[:32]
        existing = find(video_id, revision) if video_id else requests.batches().get(key)
        if existing:
            return existing
        row = {"id": key, "kind": "edition_batch", "actor": actor, "video_id": video_id,
               "state": "queued", "stage": "original" if production_id or workflow_id else "planning",
               "batch_managed": True,
               "production_id": production_id, "workflow_id": workflow_id, "source_revision": revision,
               "agent": agent.model_dump(), "editions": []}
        await requests.batches().insert(row)
        return row


def _covered(scope, locale):
    return locale == scope or scope == edition_scope.BOTH and locale in edition_scope.CHINESE


async def process(row, service):
    """Recover the same children after restart and report actual production state."""
    video_id = row["video_id"]
    if not row.get("source_revision") and (row.get("production_id") or row.get("workflow_id")):
        workflow = episodes.get(row["workflow_id"]) if row.get("workflow_id") else None
        if workflow and workflow.get("state") == "cancelled":
            await requests.update(row, state="failed", stage="cancelled", error="Encargo original cancelado.")
            return
        production_id = row.get("production_id") or (workflow or {}).get("production_id")
        original = collection("explainer_productions").get(production_id) if production_id else {}
        original = original or {}
        if original.get("agente_stage") != "listo":
            attention = original.get("state") in {"failed", "incomplete"} or (workflow or {}).get("state") == "attention"
            stage = "original_attention" if attention else "original"
            await requests.update(row, stage=stage)
            return
        video_id = video_id or original["video_id"]
        await requests.update(row, video_id=video_id)
        row = {**row, "video_id": video_id}
    revision = service.source_revision(video_id)
    if row.get("source_revision") and row["source_revision"] != revision:
        await requests.update(row, state="failed", stage="source_changed",
                              error="El original cambió. Solicita las ediciones para su revisión actual.")
        return
    locales = row.get("locales")
    if locales is None:
        locales = service.supported_locales(video_id)
        await requests.update(row, locales=locales, source_revision=revision)
    if not locales:
        await requests.update(row, state="completed", stage="no_editions")
        return

    await service.reconcile(video_id=video_id)
    checks = {locale: await edition_scope.preflight(service, video_id, locale) for locale in locales}
    children = [child for child in requests.edition_requests({"kind": "edition"})
                if child["payload"]["video_id"] == video_id and child["payload"]["source_revision"] == revision]
    outcomes, pending = [], []
    for locale, check in checks.items():
        child = next((child for child in reversed(children) if _covered(child["payload"]["locale"], locale)), None)
        action = check["next_action"]
        outcome = {"locale": locale, "state": action, "revision": check.get("revision")}
        if action in edition_scope.AVAILABLE:
            outcome["state"] = "producing" if action == "wait" else action
        elif child and child["state"] in requests.ACTIVE:
            outcome["state"] = "editorial"
        elif child and child["state"] in {"failed", "completed"}:
            job_id = check.get("job_id")
            failure = service.get_job(job_id) if job_id else {}
            recovered = row.get("recovered_jobs", [])
            if (action == "resume" and job_id not in recovered and child["state"] == "completed"
                    and "interrumpi" in (failure.get("error") or "").casefold()):
                await service.resume(job_id)
                await requests.update(row, recovered_jobs=[*recovered, job_id])
                row = {**row, "recovered_jobs": [*recovered, job_id]}
                outcome["state"] = "producing"
            else:
                outcome.update(state="attention", reason=child.get("error") or "Revisa el trabajo de esta edición.")
        elif not check["ready"]:
            outcome.update(state="attention", reason=check["issues"][0]["message"])
        else:
            outcome["state"] = "queued"
            pending.append(locale)
        outcomes.append(outcome)
    if set(edition_scope.CHINESE) <= set(checks) and any(target in pending for target in edition_scope.CHINESE):
        if all(target in pending or checks[target]["next_action"] in {"review", "ready"}
               for target in edition_scope.CHINESE):
            pending = [target for target in pending if target not in edition_scope.CHINESE] + [edition_scope.BOTH]
    for target in pending:
        await requests.create(row["actor"], f'{row["id"]}:{target}', "edition", {
            "video_id": video_id, "locale": target, "source_revision": revision,
        }, requests.AgentOptions.model_validate(row["agent"]), join_active=True, verified_agent=True, batch_managed=True)
    running = any(item["state"] in {"queued", "editorial", "producing"} for item in outcomes)
    attention = any(item["state"] == "attention" for item in outcomes)
    await requests.update(row, editions=outcomes, state="running" if running else "failed" if attention else "completed",
                          stage="editions" if running else "attention" if attention else "review")
