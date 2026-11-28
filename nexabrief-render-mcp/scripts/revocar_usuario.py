#!/usr/bin/env python3
"""Revoca una identidad MCP. Por defecto solo muestra el alcance (dry-run)."""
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
if action == 'count':
    rows = db.execute(
        'SELECT kind, COUNT(*) FROM oauth_tokens WHERE subject=? GROUP BY kind',
        (subject,),
    ).fetchall()
    print(json.dumps(dict(rows)))
elif action == 'revoke':
    cursor = db.execute('DELETE FROM oauth_tokens WHERE subject=?', (subject,))
    db.commit()
    print(cursor.rowcount)
else:
    raise SystemExit('unknown action')
db.close()
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def validate_alias(value: str) -> str:
    alias = value.strip()
    if not ALIAS_RE.fullmatch(alias) or alias in {".", ".."}:
        raise SystemExit("Alias invalido: usa 1-64 caracteres a-z, 0-9, punto, guion o guion bajo.")
    return alias


def token_counts(container: str, action: str, subject: str) -> dict[str, int] | int:
    result = subprocess.run(
        ["docker", "exec", container, "python3", "-c", DB_CODE, action, subject],
        check=True,
        capture_output=True,
        text=True,
    )
    value = result.stdout.strip()
    if action == "count":
        return {str(key): int(count) for key, count in json.loads(value).items()}
    return int(value or "0")


def write_json_in_place(path: Path, data: dict) -> None:
    """No reemplaza el inode: api_keys.json puede estar montado en el contenedor."""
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


parser = argparse.ArgumentParser(description="Revoca el acceso MCP de un alias.")
parser.add_argument("usuario", help="Alias OAuth exacto, p. ej. chatgpt-cuenta-2")
parser.add_argument("--confirmar", metavar="USUARIO", help="Ejecuta solo si coincide exactamente con el alias")
parser.add_argument("--solo-clave", action="store_true",
                    help="Retira la clave bootstrap, pero conserva sesiones OAuth")
parser.add_argument("--contenedor", default=DEFAULT_CONTAINER)
parser.add_argument("--claves", type=Path, default=DEFAULT_KEYS)
parser.add_argument("--auditoria", type=Path, default=DEFAULT_AUDIT)
args = parser.parse_args()

subject = validate_alias(args.usuario)
if args.confirmar is not None and args.confirmar != subject:
    raise SystemExit("La confirmacion debe repetir exactamente el alias.")

keys_path = args.claves
if not keys_path.is_file():
    raise SystemExit(f"No existe el archivo de claves: {keys_path}")
data = json.loads(keys_path.read_text(encoding="utf-8"))
entries = data.get("keys", [])
matching = [entry for entry in entries if entry.get("user") == subject]
try:
    counts = token_counts(args.contenedor, "count", subject)
except (subprocess.CalledProcessError, OSError) as error:
    detail = getattr(error, "stderr", "")
    raise SystemExit("No se pudo consultar la base OAuth; no se cambio nada. " + str(detail).strip())

print(f"Alias: {subject}")
print(f"Claves bootstrap registradas: {len(matching)}")
print(f"Tokens OAuth de acceso: {counts.get('access', 0)}")
print(f"Tokens OAuth de refresco: {counts.get('refresh', 0)}")

if args.confirmar != subject:
    alcance = "solo la clave bootstrap" if args.solo_clave else "la clave y todas sus sesiones OAuth"
    print(f"Simulacion; no se modifico nada. Para revocar {alcance}, agrega: --confirmar {subject}")
    raise SystemExit(0)

if not matching and not any(counts.values()):
    print("No hay claves ni sesiones que revocar.")
    raise SystemExit(0)

# Se quita primero la clave bootstrap: bloquea nuevos consentimientos y uso directo.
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

if args.solo_clave:
    try:
        append_audit(args.auditoria, {
            "event": "bootstrap_key_revoked",
            "occurred_at": utc_now(),
            "user": subject,
            "key_ids": [entry.get("id") for entry in matching if entry.get("id")],
            "oauth_sessions_preserved": True,
        })
    except OSError as error:
        print(f"ADVERTENCIA: clave quitada; auditoria no escrita: {error}")
    print(f"Clave bootstrap quitada: {bool(matching)}")
    print(f"Archivo bootstrap estandar borrado: {secret_removed}")
    print("Las sesiones OAuth siguen activas.")
    raise SystemExit(0)

try:
    revoked = token_counts(args.contenedor, "revoke", subject)
except (subprocess.CalledProcessError, OSError) as error:
    try:
        append_audit(args.auditoria, {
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
    raise SystemExit("La clave bootstrap se quito, pero fallo la revocacion OAuth. " + str(detail).strip())

try:
    append_audit(args.auditoria, {
        "event": "identity_revoked",
        "occurred_at": utc_now(),
        "user": subject,
        "key_ids": [entry.get("id") for entry in matching if entry.get("id")],
        "oauth_tokens_revoked": revoked,
        "oauth_counts_before": counts,
        "bootstrap_key_removed": bool(matching),
    })
except OSError as error:
    print(f"ADVERTENCIA: acceso revocado, auditoria no escrita: {error}")

print(f"Tokens OAuth revocados: {revoked}")
print(f"Clave bootstrap quitada: {bool(matching)}")
print(f"Archivo bootstrap estandar borrado: {secret_removed}")
print("Los otros alias y sus sesiones no se modificaron.")
