"""Runtime configuration for Nostos, loaded from environment / .env.

Defaults are chosen so the app runs out of the box with zero config: it binds
to loopback, enables auth, and stores data under ./nostos-data. Override only
what you need for deployment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# utf-8-sig tolerates a UTF-8 BOM in .env (a common Windows/Notepad gotcha that
# otherwise mangles the first key). Reading plain UTF-8 works identically.
load_dotenv(encoding="utf-8-sig")


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _csv(name: str, default: str) -> list[str]:
    return [p.strip() for p in os.getenv(name, default).split(",") if p.strip()]


@dataclass(frozen=True)
class Settings:
    # --- Server ---
    app_bind: str = field(default_factory=lambda: os.getenv("APP_BIND", "127.0.0.1"))
    app_port: int = field(default_factory=lambda: int(os.getenv("APP_PORT", "7300")))
    allowed_origins: list[str] = field(
        default_factory=lambda: _csv(
            "ALLOWED_ORIGINS", "http://localhost,http://127.0.0.1"
        )
    )

    # --- Auth ---
    auth_enabled: bool = field(default_factory=lambda: _bool("AUTH_ENABLED", True))
    admin_user: str = field(default_factory=lambda: os.getenv("NOSTOS_ADMIN_USER", "captain"))
    admin_password: str | None = field(
        default_factory=lambda: os.getenv("NOSTOS_ADMIN_PASSWORD") or None
    )
    session_ttl_hours: int = field(
        default_factory=lambda: int(os.getenv("SESSION_TTL_HOURS", "168"))
    )

    # --- Storage ---
    data_dir: Path = field(
        default_factory=lambda: Path(os.getenv("NOSTOS_DATA_DIR", "./nostos-data"))
    )

    # --- LLM providers ---
    openai_api_key: str | None = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY") or None
    )
    openai_base_url: str = field(
        default_factory=lambda: os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    )
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )
    openrouter_api_key: str | None = field(
        default_factory=lambda: os.getenv("OPENROUTER_API_KEY") or None
    )
    default_model: str = field(
        default_factory=lambda: os.getenv("NOSTOS_DEFAULT_MODEL", "gpt-4o-mini")
    )

    # --- Web search (optional) ---
    searxng_instance: str | None = field(
        default_factory=lambda: os.getenv("SEARXNG_INSTANCE") or None
    )

    @property
    def db_path(self) -> Path:
        return self.data_dir / "nostos.sqlite3"

    @property
    def memory_path(self) -> Path:
        return self.data_dir / "memory"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.memory_path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
