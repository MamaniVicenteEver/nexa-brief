"""Configuracion por entorno. Los secretos se leen de archivos montados, nunca del codigo."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    backend_url: str
    backend_token_file: Path
    api_keys_file: Path
    data_dir: Path
    host: str
    port: int
    public_host: str
    videos_por_dia: int
    trabajos_simultaneos: int
    llamadas_por_minuto: int

    @property
    def public_url(self) -> str:
        return f"https://{self.public_host}" if self.public_host else f"http://{self.host}:{self.port}"

    def allowed_hosts(self) -> list[str]:
        hosts = [f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"127.0.0.1", "localhost"]
        if self.public_host:
            hosts += [self.public_host, f"{self.public_host}:443"]
        return hosts


def load() -> Settings:
    limits = {}
    limits_file = Path(_env("LIMITS_FILE", "config/limits.json"))
    if limits_file.is_file():
        limits = json.loads(limits_file.read_text(encoding="utf-8"))
    return Settings(
        backend_url=_env("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/"),
        backend_token_file=Path(_env("BACKEND_TOKEN_FILE", "/run/secrets/agente_token")),
        api_keys_file=Path(_env("API_KEYS_FILE", "/run/secrets/api_keys")),
        data_dir=Path(_env("DATA_DIR", "/data")),
        host=_env("BIND_HOST", "0.0.0.0"),
        port=int(_env("BIND_PORT", "8780")),
        public_host=_env("PUBLIC_HOST"),
        videos_por_dia=int(limits.get("videos_por_dia", 0)),
        trabajos_simultaneos=int(limits.get("trabajos_simultaneos", 0)),
        llamadas_por_minuto=int(limits.get("llamadas_por_minuto", 0)),
    )
