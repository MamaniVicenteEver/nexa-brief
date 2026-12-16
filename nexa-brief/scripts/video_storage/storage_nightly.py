#!/usr/bin/env python3
"""Run a single daily video backup with bounded retries and a final alert."""

import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time
from zoneinfo import ZoneInfo

from storage_supervisor import atomic_json, cycle, profile_schema
from storage_worker import MIN_FREE_BYTES, mount_guard

ZONE = ZoneInfo("America/La_Paz")
MAX_ATTEMPTS = 4
RETRY_DELAY = 300

NOTIFY = """
import asyncio
import json
from pathlib import Path
import sys
from src.adapters.realtime.shared_events import SharedEventRelay
from src.config.profile_layout import layout_for_settings
from src.config.settings import settings
from src.core.data import collection
from src.core.notification import Notification
from src.core.notification_tracker import create
from src.core.realtime.event_bus import get_event_bus

data = json.load(sys.stdin)
layout = layout_for_settings(settings)
if layout.root.resolve() != Path(data['profile']).resolve():
    raise RuntimeError('The API is serving a different profile')

async def publish():
    if collection('notifications').get(data['id']):
        return
    bus = get_event_bus()
    bus.bridge = SharedEventRelay(layout.system_dir if layout.schema_version >= 2 else settings.data_dir, bus).publish
    await create(Notification(notification_id=data['id'], type='video_failed', severity='error',
                              title='Falló el respaldo nocturno de videos', message=data['message']))

asyncio.run(publish())
"""


def validate_destination(config):
    mount = Path(config["mount"])
    mount_guard(mount, config["uuid"])
    root = mount / "nexa-brief"
    destination = root / "producciones"
    for directory in (root, destination, destination / ".generations"):
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise RuntimeError("La ruta de respaldos no es un directorio seguro")
    writable = destination if destination.is_dir() else root
    if not writable.is_dir() or not os.access(writable, os.W_OK | os.X_OK):
        raise RuntimeError("El destino de respaldos no permite escritura")
    usage = os.statvfs(mount)
    if usage.f_bavail * usage.f_frsize < MIN_FREE_BYTES:
        raise RuntimeError("El HDD no tiene el espacio libre mínimo")
    if value := config.get("external_render_root"):
        renders = Path(value)
        expected = mount / "profiles" / Path(config["profile"]).name / "renders"
        if renders != expected or renders.resolve() != expected or not renders.is_dir() or not os.access(renders, os.R_OK | os.X_OK):
            raise RuntimeError("El directorio externo de renders no coincide con el perfil o no es legible")


def backup_once(config):
    try:
        validate_destination(config)
    except RuntimeError as exc:
        return str(exc)
    status = cycle(config, clean=False)
    errors = status["error_count"]
    counts = status["counts"]
    reasons = []
    if errors:
        reasons.append(f"{errors} videos o eventos con problemas de origen")
    if counts.get("error", 0):
        reasons.append(f"{counts['error']} copias en error")
    if counts.get("queued", 0):
        reasons.append(f"{counts['queued']} copias pendientes")
    if status["storage_paused"]:
        reasons.append("escritura pausada por falta de espacio")
    if status["worker_error"]:
        reasons.append(f"fallo del proceso de copia ({status['worker_error']})")
    return ", ".join(reasons) or None


def notify_failure(config, status):
    payload = {
        "profile": config["profile"],
        "id": f"nightly-video-backup-{status['date']}",
        "message": (f"El respaldo del {status['date']} quedó incompleto después de "
                    f"{status['attempts']} intentos. Último resultado: {status['error']}."),
    }
    subprocess.run(
        ["docker", "exec", "-i", config.get("api_container", "nexa-brief-api-1"),
         "/app/.venv/bin/python", "-B", "-c", NOTIFY],
        input=json.dumps(payload), text=True, timeout=30, check=True,
    )


def run_daily(config, state_path, day):
    if state_path.exists():
        previous = json.loads(state_path.read_text())
        if previous["date"] == day:
            print(f"Video backup already started on {day}.", flush=True)
            return 0 if previous["state"] == "done" else 1
    status = {"date": day, "state": "running", "attempts": 0, "error": None, "reported": False}
    for attempt in range(1, MAX_ATTEMPTS + 1):
        status["attempts"] = attempt
        atomic_json(state_path, status)
        try:
            status["error"] = backup_once(config)
        except Exception as exc:
            status["error"] = f"fallo del proceso de respaldo ({type(exc).__name__})"
        if status["error"] is None:
            status["state"] = "done"
            atomic_json(state_path, status)
            print(f"Video backup completed on attempt {attempt}.", flush=True)
            return 0
        atomic_json(state_path, status)
        print(f"Video backup attempt {attempt}/{MAX_ATTEMPTS}: {status['error']}", flush=True)
        if attempt < MAX_ATTEMPTS:
            time.sleep(RETRY_DELAY)
    status["state"] = "failed"
    atomic_json(state_path, status)
    try:
        notify_failure(config, status)
        status["reported"] = True
        atomic_json(state_path, status)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Could not notify Nexa ({type(exc).__name__}). See {state_path}.", flush=True)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Validate the destination without writing")
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    if args.check:
        validate_destination(config)
        print("Video backup destination verified.")
        return 0
    if config.get("backup_enabled") is not False:
        parser.error("The continuous supervisor must run in cleanup-only mode")
    profile = Path(config["profile"])
    state_dir = profile / (".system/runtime/video_backups" if profile_schema(profile) >= 2 else "data/video_backups")
    state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state_dir / "nightly.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        return run_daily(config, state_dir / "nightly-status.json", datetime.now(ZONE).date().isoformat())


if __name__ == "__main__":
    raise SystemExit(main())
