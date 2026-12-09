"""Environment settings. Secrets come from mounted files, never from source code."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _limit(limits: dict, name: str, legacy_name: str) -> int:
    """Accept existing installations while preferring English configuration."""
    if name in limits and legacy_name in limits and limits[name] != limits[legacy_name]:
        raise ValueError(f"Conflicting values for {name} and its legacy alias")
    return int(limits.get(name, limits.get(legacy_name, 0)))


@dataclass(frozen=True)
class Settings:
    backend_url: str
    backend_token_file: Path
    api_keys_file: Path
    data_dir: Path
    host: str
    port: int
    public_host: str
    daily_video_limit: int
    concurrent_job_limit: int
    requests_per_minute: int
    daily_image_limit: int = 0
    schedule_token_file: Path = Path("/run/secrets/schedule_token")

    @property
    def public_url(self) -> str:
        return f"https://{self.public_host}" if self.public_host else f"http://{self.host}:{self.port}"

    def allowed_hosts(self) -> list[str]:
        hosts = [f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"127.0.0.1", "localhost"]
        if self.public_host:
            hosts += [self.public_host, f"{self.public_host}:443"]
        return hosts


def load_settings() -> Settings:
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
        daily_video_limit=_limit(limits, "daily_video_limit", "videos_por_dia"),
        concurrent_job_limit=_limit(limits, "concurrent_job_limit", "trabajos_simultaneos"),
        requests_per_minute=_limit(limits, "requests_per_minute", "llamadas_por_minuto"),
        daily_image_limit=_limit(limits, "daily_image_limit", "imagenes_por_dia"),
        schedule_token_file=Path(_env("NEXA_SCHEDULE_TOKEN_FILE", "/run/secrets/schedule_token")),
    )


load = load_settings
