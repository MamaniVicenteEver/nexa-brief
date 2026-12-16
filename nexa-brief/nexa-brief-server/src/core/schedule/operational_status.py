"""Read-only projection of recording, recovery and publication state."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

from src.core.schedule.recovery import OPEN, timestamp


REASONS = {
    "vps_unavailable": "El VPS no responde. La orden sigue en cola.",
    "reserved_capacity": "Se está protegiendo el horario de otra grabación.",
    "reservation_due": "Hay una grabación reservada con prioridad.",
    "outside_window": "Espera la próxima franja autorizada.",
    "insufficient_window": "El video no cabe en el tiempo disponible.",
    "reconciling": "Verificando el intento anterior en el VPS.",
    "transport_interrupted": "Se interrumpió la conexión con el VPS. Se comprobará el intento anterior.",
    "attempt_expired": "El intento anterior terminó o venció sin un resultado recuperable.",
    "retry_limit": "Se agotaron los intentos automáticos. Requiere revisión.",
}


def _in_period(row, fields, start, end):
    return any((moment := timestamp(row.get(field))) is not None and start <= moment < end for field in fields)


def _category_matches(value, requested):
    return not requested or value == requested or value.startswith(requested + "/")


def _publication_link(value):
    if not isinstance(value, str):
        return None
    try:
        url = urlsplit(value)
        if url.scheme == "https" and url.hostname and not url.username and not url.password:
            return value
    except ValueError:
        pass
    return None


def report(rows, entries, jobs, *, start=None, end=None, category=None, limit=25, now=None, vps=None):
    now = now or datetime.now(timezone.utc)
    start = start or now - timedelta(hours=24)
    end = end or now + timedelta(hours=24)
    if not start < end or end - start > timedelta(days=31):
        raise ValueError("El período del informe debe tener entre 1 segundo y 31 días.")
    by_job = {job["job_id"]: job for job in jobs if job.get("job_id")}
    episode_by_entry = {entry_id: row for row in rows for entry_id in row.get("queue_entry_ids", [])}
    recording_count, publication_count, preparation_count = Counter(), Counter(), Counter()
    recordings, publications, incidents, preparation = [], [], [], []
    for row in rows:
        if not _category_matches(row.get("category_path") or "", category):
            continue
        record_in_period = _in_period(
            row, ("record_at", "record_initial_at", "record_started_at", "record_finished_at", "record_retry_at"),
            start, end,
        )
        state = row.get("record_state")
        reason = row.get("record_wait_code")
        latest_incident = row.get("record_last_incident") or {}
        job = by_job.get(row.get("scheduled_job_id"))
        if record_in_period and state and state != "none":
            if row.get("state") == "cancelled":
                state = "cancelled"
            elif state in {"interrupted", "failed"} or (state in OPEN and row.get("state") == "attention"):
                state = "needs_review"
            elif state in {"scheduled", "waiting_preparation"} and reason:
                state = "waiting_recovery"
            elif state == "done" and row.get("reuse_recording_id"):
                state = "reused"
            elif state == "done":
                state = "ready"
            recording_count[state] += 1
            item = {
                "episode_id": row["workflow_id"], "title": row.get("topic"), "state": state,
                "formats": row.get("formats", []), "scheduled_at": row.get("record_initial_at") or row.get("record_at"),
                "next_check_at": row.get("record_retry_at"), "finished_at": row.get("record_finished_at"),
                "reason": REASONS.get(reason), "attempts": row.get("record_attempt_count", 0),
                "next_action": (
                    "Revisar el episodio en Programación." if state == "needs_review" else
                    "Esperar la recuperación automática." if state == "waiting_recovery" else None
                ),
                "library_url": ("/biblioteca/" + quote(job["job_id"], safe="") if job and state in {"ready", "reused"} else None),
            }
            recordings.append(item)
            if state == "needs_review" or reason or latest_incident:
                incident_code = reason or latest_incident.get("code") or "recording_needs_review"
                incidents.append({
                    "episode_id": row["workflow_id"], "title": row.get("topic"),
                    "code": incident_code,
                    "message": REASONS.get(incident_code, "La grabación requiere revisión en Programación."),
                    "updated_at": latest_incident.get("at") or row.get("updated_at"),
                    "next_check_at": row.get("record_retry_at"),
                    "resolved_at": row.get("record_finished_at") if state in {"ready", "reused"} else None,
                })
        if row.get("preparation") and _in_period(row, ("prepare_at", "created_at"), start, end):
            state = row.get("editorial_state") or (
                "ready" if row.get("state") in {"ready", "rendered", "publication_scheduled", "publishing", "done"}
                else row.get("state", "scheduled")
            )
            preparation_count[state] += 1
            preparation.append({"episode_id": row["workflow_id"], "title": row.get("topic"), "state": state})

    for entry in entries:
        if entry.get("content_kind", "video") != "video":
            continue
        job = by_job.get(entry.get("job_id")) or {}
        owner = episode_by_entry.get(entry.get("entry_id")) or {}
        if not _category_matches(job.get("category") or owner.get("category_path") or "", category):
            continue
        if not _in_period(entry, ("scheduled_at", "processed_at", "updated_at"), start, end):
            continue
        state = entry.get("status") or "queued"
        publication_count[state] += 1
        item = {
            "episode_id": owner.get("workflow_id"), "title": job.get("title") or owner.get("topic"),
            "platform": entry.get("platform"), "state": state,
            "scheduled_at": entry.get("scheduled_at"), "processed_at": entry.get("processed_at"),
            "url": _publication_link(entry.get("url")) if state == "published" else None,
        }
        publications.append(item)
        if state in {"failed", "outcome_unknown"}:
            incidents.append({
                "episode_id": owner.get("workflow_id"), "title": item["title"],
                "code": f"publication_{state}", "updated_at": entry.get("updated_at"),
                "message": ("Verifica la publicación en la plataforma antes de repetirla." if state == "outcome_unknown"
                            else "La plataforma rechazó la publicación o la entrega falló."),
            })

    upcoming = sorted(
        (x for x in recordings if x["state"] in OPEN | {"waiting_recovery"}
         and timestamp(x["next_check_at"] or x["scheduled_at"])),
        key=lambda x: timestamp(x["next_check_at"] or x["scheduled_at"]),
    )
    return {
        "observed_at": now.isoformat(), "from": start.isoformat(), "to": end.isoformat(),
        "category": category, "vps": vps or {"state": "unknown", "checked_at": None},
        "recordings": {"counts": dict(recording_count), "items": recordings[:limit]},
        "preparation": {"counts": dict(preparation_count), "items": preparation[:limit]},
        "publications": {"counts": dict(publication_count), "items": publications[:limit]},
        "incidents": {"total": len(incidents), "items": sorted(incidents, key=lambda x: x.get("updated_at") or "", reverse=True)[:limit]},
        "next_recording": upcoming[0] if upcoming else None,
    }
