#!/usr/bin/env python3
"""Crea o rota una clave de acceso MCP guardando únicamente su hash en JSON."""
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
ALLOWED_SCOPES = {"video:create", "video:read", "components:write"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def validate_alias(value: str) -> str:
    alias = value.strip()
    if not ALIAS_RE.fullmatch(alias) or alias in {".", ".."}:
        raise SystemExit("Alias invalido: usa 1-64 caracteres a-z, 0-9, punto, guion o guion bajo.")
    return alias


def parse_scopes(value: str) -> list[str]:
    scopes = [item.strip() for item in value.split(",") if item.strip()]
    if not scopes or len(scopes) != len(set(scopes)):
        raise SystemExit("Scopes invalidos: indica al menos uno y no repitas valores.")
    unknown = sorted(set(scopes) - ALLOWED_SCOPES)
    if unknown:
        raise SystemExit("Scopes no reconocidos: " + ", ".join(unknown))
    return sorted(scopes)


def write_json_in_place(path: Path, data: dict) -> None:
    """Preserva el inode del archivo, ya que puede estar montado en el contenedor."""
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
    description="Crea/rota una credencial bootstrap para una identidad MCP."
)
parser.add_argument("usuario", help="Alias interno por cuenta, p. ej. chatgpt-cuenta-2")
parser.add_argument("--archivo", default=str(DEFAULT_KEYS), help="JSON de hashes de API")
parser.add_argument("--salida", help="Ruta segura para guardar el secreto una sola vez (modo 600)")
parser.add_argument("--auditoria", default=str(DEFAULT_AUDIT), help="JSONL de eventos sin secretos")
parser.add_argument("--scopes", default="video:create,video:read")
args = parser.parse_args()

usuario = validate_alias(args.usuario)
scopes = parse_scopes(args.scopes)
path = Path(args.archivo)
audit_path = Path(args.auditoria)
path.parent.mkdir(parents=True, exist_ok=True)
data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"keys": []}
entries = data.get("keys", [])
if not isinstance(entries, list):
    raise SystemExit("Formato invalido: 'keys' debe ser una lista.")
previous = [entry for entry in entries if entry.get("user") == usuario]

key = "nbr_" + secrets.token_urlsafe(32)
now = utc_now()
key_id = str(uuid.uuid4())
entry = {
    "id": key_id,
    "user": usuario,
    "scopes": scopes,
    "created_at": now,
    "created_at_source": "nueva_clave.py",
    "sha256": hashlib.sha256(key.encode("utf-8")).hexdigest(),
}

out = Path(args.salida) if args.salida else None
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

data["keys"] = [item for item in entries if item.get("user") != usuario] + [entry]
write_json_in_place(path, data)

# Quita la copia bootstrap anterior de la ruta estándar al rotar a otra ruta.
default_secret = DEFAULT_KEY_DIR / f"{usuario}.key"
if previous and default_secret.exists() and (out is None or out.resolve() != default_secret.resolve()):
    default_secret.unlink()

try:
    append_audit(audit_path, {
        "event": "key_rotated" if previous else "key_created",
        "occurred_at": now,
        "user": usuario,
        "key_id": key_id,
        "previous_key_ids": [item.get("id") for item in previous if item.get("id")],
        "scopes": scopes,
    })
except OSError as error:
    print(f"ADVERTENCIA: clave creada pero no se pudo escribir auditoria: {error}")

if out:
    print(f"Clave de {usuario} guardada en {out} (permisos 600).")
else:
    print("Copia esta clave ahora; no se volvera a mostrar:")
    print(key)
