"""Application settings. Secrets arrive only through environment variables."""

import os
import tempfile
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SMOG_", env_file=".env", extra="ignore")

    # sqlite keeps a zero-dependency local run; production uses PostgreSQL/Supabase.
    database_url: str = "sqlite:///./smogsaathi.db"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"
    openaq_api_key: str | None = None
    # fixture = recorded sample data for offline development, labelled in the UI.
    # openaq  = live OpenAQ ingestion with CPCB-method computed AQI.
    data_provider: str = "fixture"
    scheduler_enabled: bool = True
    ingestion_interval_minutes: int = 15
    freshness_threshold_hours: float = 3.0
    # Readings older than this are unusable, not merely Delayed: skipped at
    # ingestion and treated as Unavailable at serve time (OpenAQ lists some
    # stations whose last reading is years old).
    max_reading_age_hours: float = 168.0  # 7 days
    admin_token: str = "dev-admin"
    cron_secret: str | None = None  # falls back to Vercel's CRON_SECRET env var
    assistant_rate_limit_per_minute: int = 10
    assistant_max_question_chars: int = 1000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return configured CORS origins as trimmed, nonempty strings."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()


def normalise_postgres_url(url: str) -> str:
    """Force the psycopg driver and drop non-libpq query params.

    The Vercel Supabase integration appends `supa=base-pooler.x` for its own
    tooling; libpq rejects it with `invalid connection option "supa"`.
    """
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            url = "postgresql+psycopg://" + url[len(scheme) :]
            break
    if not url.startswith("postgresql"):
        return url  # e.g. sqlite URLs pass through untouched
    parts = urlsplit(url)
    query = urlencode(
        [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "supa"]
    )
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def _supabase_postgres_url() -> str | None:
    """Vercel Supabase integration injects SMOG_POSTGRES_URL (pooled) and
    SMOG_POSTGRES_URL_NON_POOLING. Prefer the pooled URL for serverless."""
    for key in ("SMOG_POSTGRES_URL", "SMOG_POSTGRES_URL_NON_POOLING"):
        url = os.environ.get(key)
        if url:
            return normalise_postgres_url(url)
    return None


_supabase_url = None if "SMOG_DATABASE_URL" in os.environ else _supabase_postgres_url()
if _supabase_url:
    settings.database_url = _supabase_url

# Vercel serverless: filesystem is read-only except /tmp, and background
# schedulers do not run. Ingestion is driven by Vercel Cron instead.
if os.environ.get("VERCEL"):
    if "SMOG_DATABASE_URL" not in os.environ and not _supabase_url:
        # Ephemeral demo storage; /tmp on Vercel, $TMPDIR elsewhere.
        settings.database_url = f"sqlite:///{tempfile.gettempdir()}/smogsaathi.db"
    if "SMOG_SCHEDULER_ENABLED" not in os.environ:
        settings.scheduler_enabled = False
