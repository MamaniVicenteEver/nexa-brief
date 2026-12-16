#!/usr/bin/env python3
"""Install the midnight video backup for an existing cleanup-only installation."""

import json
from pathlib import Path
import subprocess

from storage_nightly import validate_destination

CALENDAR = "*-*-* 00:00:00 America/La_Paz"


def main():
    home = Path.home()
    config_path = home / ".config/nexa-brief/video-storage.json"
    config = json.loads(config_path.read_text())
    if config.get("backup_enabled") is not False:
        raise SystemExit("Configure the existing video storage supervisor in cleanup-only mode first")
    validate_destination(config)
    runner = Path(__file__).resolve().with_name("storage_nightly.py")
    units = home / ".config/systemd/user"
    units.mkdir(parents=True, exist_ok=True)
    service = units / "nexa-video-backup-nightly.service"
    timer = units / "nexa-video-backup-nightly.timer"
    service.write_text(f"""[Unit]
Description=Nexa Brief - nightly verified video backup

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -B {json.dumps(str(runner))} --config {json.dumps(str(config_path))}
UMask=0077
Nice=15
IOSchedulingClass=idle
MemoryMax=768M
NoNewPrivileges=true
TimeoutStartSec=12h
""")
    timer.write_text(f"""[Unit]
Description=Nexa Brief - video backup at midnight Bolivia time

[Timer]
OnCalendar={CALENDAR}
Persistent=false
AccuracySec=1s
Unit=nexa-video-backup-nightly.service

[Install]
WantedBy=timers.target
""")
    subprocess.run(["systemd-analyze", "calendar", CALENDAR], check=True)
    subprocess.run(["systemd-analyze", "--user", "verify", str(service), str(timer)], check=True)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", timer.name], check=True)


if __name__ == "__main__":
    main()
