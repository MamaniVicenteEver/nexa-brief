#!/usr/bin/env python3
"""Create or rotate an MCP access key while storing only its hash in JSON."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import uuid

BASE = Path.home() / ".config/nexabrief-render-mcp"
DEFAULT_KEYS = BASE / "api_keys.json"
DEFAULT_KEY_DIR = BASE / "keys"
DEFAULT_AUDIT = BASE / "key_audit.jsonl"
ALIAS_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")
ALLOWED_SCOPES = {"video:create", "video:read", "image:create", "image:read", "components:write"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def validate_alias(value: str) -> str:
    alias = value.strip()
    if not ALIAS_RE.fullmatch(alias) or alias in {".", ".."}:
        raise SystemExit("Invalid alias: use 1-64 letters a-z, digits, dots, hyphens or underscores.")
    return alias


def parse_scopes(value: str) -> list[str]:
    scopes = [item.strip() for item in value.split(",") if item.strip()]
    if not scopes or len(scopes) != len(set(scopes)):
        raise SystemExit("Invalid scopes: provide at least one and do not repeat values.")
    unknown = sorted(set(scopes) - ALLOWED_SCOPES)
    if unknown:
        raise SystemExit("Unknown scopes: " + ", ".join(unknown))
    return sorted(scopes)


def write_json_in_place(path: Path, data: dict) -> None:
    """Preserve the inode because the file may be mounted in the container."""
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(path, mode)


def append_audit(path: Path, event: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, (json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n").encode())
        os.fsync(fd)
    finally:
        os.close(fd)


parser = argparse.ArgumentParser(
    description="Create or rotate a bootstrap credential for an MCP identity."
)
parser.add_argument("user", help="Internal per-account alias, e.g. chatgpt-account-2")
parser.add_argument("--file", "--archivo", dest="file", default=str(DEFAULT_KEYS), help="JSON file containing API key hashes")
parser.add_argument("--output", "--salida", dest="output", help="Secure path to write the secret once (mode 600)")
parser.add_argument("--audit", "--auditoria", dest="audit", default=str(DEFAULT_AUDIT), help="JSONL audit events without secrets")
parser.add_argument("--scopes", default="video:create,video:read,image:create,image:read")
args = parser.parse_args()

user = validate_alias(args.user)
scopes = parse_scopes(args.scopes)
path = Path(args.file)
audit_path = Path(args.audit)
path.parent.mkdir(parents=True, exist_ok=True)
data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"keys": []}
entries = data.get("keys", [])
if not isinstance(entries, list):
    raise SystemExit("Invalid format: 'keys' must be a list.")
previous = [entry for entry in entries if entry.get("user") == user]

key = "nbr_" + secrets.token_urlsafe(32)
now = utc_now()
key_id = str(uuid.uuid4())
entry = {
    "id": key_id,
    "user": user,
    "scopes": scopes,
    "created_at": now,
    "created_at_source": "create_key.py",
    "sha256": hashlib.sha256(key.encode("utf-8")).hexdigest(),
}

out = Path(args.output) if args.output else None
if out:
    out.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(key + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise

data["keys"] = [item for item in entries if item.get("user") != user] + [entry]
write_json_in_place(path, data)

# Remove the previous standard bootstrap key when rotating to another path.
default_secret = DEFAULT_KEY_DIR / f"{user}.key"
if previous and default_secret.exists() and (out is None or out.resolve() != default_secret.resolve()):
    default_secret.unlink()

try:
    append_audit(audit_path, {
        "event": "key_rotated" if previous else "key_created",
        "occurred_at": now,
        "user": user,
        "key_id": key_id,
        "previous_key_ids": [item.get("id") for item in previous if item.get("id")],
        "scopes": scopes,
    })
except OSError as error:
    print(f"WARNING: key was created but the audit record could not be written: {error}")

if out:
    print(f"Key for {user} saved to {out} (mode 600).")
else:
    print("Copy this key now; it will not be shown again:")
    print(key)
