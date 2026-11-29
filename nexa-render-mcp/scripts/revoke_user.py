#!/usr/bin/env python3
"""Revoke an MCP identity; the default is a read-only dry run."""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
from datetime import datetime, timezone
from pathlib import Path

BASE = Path.home() / ".config/nexabrief-render-mcp"
DEFAULT_CONTAINER = "nexabrief-render-mcp"
DEFAULT_KEYS = BASE / "api_keys.json"
DEFAULT_KEY_DIR = BASE / "keys"
DEFAULT_AUDIT = BASE / "key_audit.jsonl"
ALIAS_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")

DB_CODE = """
import json
import sqlite3
import sys

action, subject = sys.argv[1], sys.argv[2]
db = sqlite3.connect('/data/oauth.db', timeout=15)
db.execute('PRAGMA busy_timeout=15000')
db.execute('BEGIN IMMEDIATE')
has_codes = db.execute(
    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='oauth_authorization_codes'"
).fetchone() is not None
if action == 'count':
    rows = db.execute(
        'SELECT kind, COUNT(*) FROM oauth_tokens WHERE subject=? GROUP BY kind',
        (subject,),
    ).fetchall()
    counts = dict(rows)
    if has_codes:
        counts['authorization_code'] = db.execute(
            'SELECT COUNT(*) FROM oauth_authorization_codes WHERE subject=?', (subject,)
        ).fetchone()[0]
    db.commit()
    print(json.dumps(counts))
elif action == 'revoke':
    cursor = db.execute('DELETE FROM oauth_tokens WHERE subject=?', (subject,))
    token_count = cursor.rowcount
    code_count = 0
    if has_codes:
        code_count = db.execute(
            'DELETE FROM oauth_authorization_codes WHERE subject=?', (subject,)
        ).rowcount
    db.commit()
    print(json.dumps({'tokens': token_count, 'authorization_codes': code_count}))
else:
    raise SystemExit('unknown action')
db.close()
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def validate_alias(value: str) -> str:
    alias = value.strip()
    if not ALIAS_RE.fullmatch(alias) or alias in {".", ".."}:
        raise SystemExit("Invalid alias: use 1-64 letters a-z, digits, dots, hyphens or underscores.")
    return alias


def token_counts(container: str, action: str, subject: str) -> dict[str, int]:
    result = subprocess.run(
        ["docker", "exec", container, "python3", "-c", DB_CODE, action, subject],
        check=True,
        capture_output=True,
        text=True,
    )
    value = result.stdout.strip()
    return {str(key): int(count) for key, count in json.loads(value or "{}").items()}


def write_json_in_place(path: Path, data: dict) -> None:
    """Preserve the inode: api_keys.json may be mounted in the container."""
    mode = stat.S_IMODE(path.stat().st_mode)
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


parser = argparse.ArgumentParser(description="Revoke MCP access for an alias.")
parser.add_argument("user", help="Exact OAuth alias, e.g. chatgpt-account-2")
parser.add_argument("--confirm", "--confirmar", dest="confirm", metavar="USER", help="Execute only when it exactly matches the alias")
parser.add_argument("--key-only", "--solo-clave", dest="key_only", action="store_true",
                    help="Remove the bootstrap key while preserving OAuth sessions")
parser.add_argument("--container", "--contenedor", dest="container", default=DEFAULT_CONTAINER)
parser.add_argument("--keys", "--claves", dest="keys", type=Path, default=DEFAULT_KEYS)
parser.add_argument("--audit", "--auditoria", dest="audit", type=Path, default=DEFAULT_AUDIT)
args = parser.parse_args()

subject = validate_alias(args.user)
if args.confirm is not None and args.confirm != subject:
    raise SystemExit("Confirmation must exactly match the alias.")

keys_path = args.keys
if not keys_path.is_file():
    raise SystemExit(f"Key file does not exist: {keys_path}")
data = json.loads(keys_path.read_text(encoding="utf-8"))
entries = data.get("keys", [])
matching = [entry for entry in entries if entry.get("user") == subject]
try:
    counts = token_counts(args.container, "count", subject)
except (subprocess.CalledProcessError, OSError) as error:
    detail = getattr(error, "stderr", "")
    raise SystemExit("Could not query the OAuth database; no changes were made. " + str(detail).strip())

print(f"Alias: {subject}")
print(f"Registered bootstrap keys: {len(matching)}")
print(f"OAuth access tokens: {counts.get('access', 0)}")
print(f"OAuth refresh tokens: {counts.get('refresh', 0)}")
print(f"Pending authorization codes: {counts.get('authorization_code', 0)}")

if args.confirm != subject:
    scope_description = "only the bootstrap key" if args.key_only else "the key and all its OAuth sessions"
    print(f"Dry run; no changes were made. To revoke {scope_description}, add: --confirm {subject}")
    raise SystemExit(0)

if not matching and not any(counts.values()):
    print("No keys or sessions to revoke.")
    raise SystemExit(0)

# Remove the bootstrap key first to block new consent and direct access.
if matching:
    mode = stat.S_IMODE(keys_path.stat().st_mode)
    data["keys"] = [entry for entry in entries if entry.get("user") != subject]
    write_json_in_place(keys_path, data)
    os.chmod(keys_path, mode)

secret_file = DEFAULT_KEY_DIR / f"{subject}.key"
secret_removed = False
if secret_file.is_file():
    secret_file.unlink()
    secret_removed = True

if args.key_only:
    try:
        append_audit(args.audit, {
            "event": "bootstrap_key_revoked",
            "occurred_at": utc_now(),
            "user": subject,
            "key_ids": [entry.get("id") for entry in matching if entry.get("id")],
            "oauth_sessions_preserved": True,
        })
    except OSError as error:
        print(f"WARNING: key removed; audit record was not written: {error}")
    print(f"Bootstrap key removed: {bool(matching)}")
    print(f"Standard bootstrap file removed: {secret_removed}")
    print("OAuth sessions remain active.")
    raise SystemExit(0)

try:
    revoked = token_counts(args.container, "revoke", subject)
except (subprocess.CalledProcessError, OSError) as error:
    try:
        append_audit(args.audit, {
            "event": "revocation_partial",
            "occurred_at": utc_now(),
            "user": subject,
            "key_ids": [entry.get("id") for entry in matching if entry.get("id")],
            "bootstrap_key_removed": bool(matching),
            "oauth_revoke_succeeded": False,
        })
    except OSError:
        pass
    detail = getattr(error, "stderr", "")
    raise SystemExit("The bootstrap key was removed, but OAuth revocation failed. " + str(detail).strip())

try:
    append_audit(args.audit, {
        "event": "identity_revoked",
        "occurred_at": utc_now(),
        "user": subject,
        "key_ids": [entry.get("id") for entry in matching if entry.get("id")],
        "oauth_tokens_revoked": revoked["tokens"],
        "authorization_codes_revoked": revoked["authorization_codes"],
        "oauth_counts_before": counts,
        "bootstrap_key_removed": bool(matching),
    })
except OSError as error:
    print(f"WARNING: access revoked, audit record was not written: {error}")

print(f"OAuth tokens revoked: {revoked['tokens']}")
print(f"Authorization codes revoked: {revoked['authorization_codes']}")
print(f"Bootstrap key removed: {bool(matching)}")
print(f"Standard bootstrap file removed: {secret_removed}")
print("Other aliases and sessions were not changed.")
