"""Runtime configuration loaded from environment variables.

The single-user pilot reads from `.env` at the repo root (loaded by main.py
via python-dotenv if present; falls back to actual env vars).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    supabase_url: str
    supabase_service_key: str
    supabase_anon_key: str
    tokenrouter_api_key: str
    pilot_access_token: str
    sqlite_path: Path
    storage_bucket: str = "yuun-captures"
    tokenrouter_base_url: str = "https://api.tokenrouter.com/v1"
    tokenrouter_model: str = "anthropic/claude-sonnet-4.6"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.tokenrouter_api_key) and not self.tokenrouter_api_key.startswith("<")


def load_settings() -> Settings:
    # Best-effort .env load — keep dependency-free.
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

    return Settings(
        supabase_url=os.environ.get("SUPABASE_URL", ""),
        supabase_service_key=os.environ.get("SUPABASE_SERVICE_KEY", ""),
        supabase_anon_key=os.environ.get("SUPABASE_ANON_KEY", ""),
        tokenrouter_api_key=os.environ.get("TOKENROUTER_API_KEY", ""),
        pilot_access_token=os.environ.get("PILOT_ACCESS_TOKEN", ""),
        sqlite_path=REPO_ROOT / "data" / "yuun.db",
    )


SETTINGS = load_settings()
