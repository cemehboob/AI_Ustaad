"""Per-request / per-user Supabase client factory and configuration loader.

Security invariants:
- NEVER cache an authenticated Supabase client globally across users.
- NEVER use a Supabase service-role key for ordinary user operations.
- Secrets are read from Streamlit secrets or environment variables only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class AppConfig:
    supabase_url: str
    supabase_anon_key: str
    ai_provider: str
    ai_enabled: bool
    groq_api_key: str
    groq_model: str
    groq_failover_model: str
    gemini_api_key: str
    gemini_model: str
    ai_daily_user_quota: int
    ai_daily_global_quota: int
    ai_timeout_seconds: float
    ai_max_retries: int

    @property
    def is_supabase_configured(self) -> bool:
        return bool(
            self.supabase_url
            and self.supabase_anon_key
            and "your-project-ref" not in self.supabase_url
            and "your-supabase-anon-key" not in self.supabase_anon_key
        )


def _read_setting(key: str, default: str = "") -> str:
    """Read a setting from Streamlit secrets (if available) or environment."""
    env_val = os.getenv(key)
    if env_val is not None and env_val != "":
        return env_val
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


def load_config() -> AppConfig:
    ai_enabled_raw = _read_setting("AI_ENABLED", "false").strip().lower()
    return AppConfig(
        supabase_url=_read_setting("SUPABASE_URL", "").strip(),
        supabase_anon_key=_read_setting("SUPABASE_ANON_KEY", "").strip(),
        ai_provider=_read_setting("AI_PROVIDER", "disabled").strip().lower(),
        ai_enabled=ai_enabled_raw in {"1", "true", "yes", "on"},
        groq_api_key=_read_setting("GROQ_API_KEY", "").strip(),
        groq_model=_read_setting("GROQ_MODEL", "openai/gpt-oss-20b").strip(),
        groq_failover_model=_read_setting("GROQ_FAILOVER_MODEL", "").strip(),
        gemini_api_key=_read_setting("GEMINI_API_KEY", "").strip(),
        gemini_model=_read_setting("GEMINI_MODEL", "gemini-2.0-flash").strip(),
        ai_daily_user_quota=max(1, int(_read_setting("AI_DAILY_USER_QUOTA", "20"))),
        ai_daily_global_quota=max(1, int(_read_setting("AI_DAILY_GLOBAL_QUOTA", "500"))),
        ai_timeout_seconds=max(2.0, float(_read_setting("AI_TIMEOUT_SECONDS", "15"))),
        ai_max_retries=max(0, min(3, int(_read_setting("AI_MAX_RETRIES", "1")))),
    )


def create_anon_client(config: AppConfig | None = None) -> Any | None:
    """Create a fresh anonymous Supabase client (never shared with user JWTs)."""
    cfg = config or load_config()
    if not cfg.is_supabase_configured:
        return None
    from supabase import create_client

    return create_client(cfg.supabase_url, cfg.supabase_anon_key)


def create_user_client(
    access_token: str | None,
    refresh_token: str | None = None,
    config: AppConfig | None = None,
) -> Any | None:
    """Create a fresh per-user Supabase client bound to the caller's JWT.

    This guarantees PostgREST evaluates RLS policies against auth.uid() for this
    specific user and never leaks another user's session.
    """
    cfg = config or load_config()
    if not cfg.is_supabase_configured or not access_token:
        return None
    from supabase import create_client

    client = create_client(cfg.supabase_url, cfg.supabase_anon_key)
    client.postgrest.auth(access_token)
    if refresh_token:
        try:
            client.auth.set_session(access_token, refresh_token)
        except Exception:
            # PostgREST JWT header is already attached; auth session refresh is optional.
            pass
    return client
