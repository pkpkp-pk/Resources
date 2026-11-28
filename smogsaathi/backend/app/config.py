"""Application settings. Secrets arrive only through environment variables."""
import os
import tempfile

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
    admin_token: str = "dev-admin"
    cron_secret: str | None = None  # falls back to Vercel's CRON_SECRET env var
    assistant_rate_limit_per_minute: int = 10
    assistant_max_question_chars: int = 1000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()

# Vercel serverless: filesystem is read-only except /tmp, and background
# schedulers do not run. Ingestion is driven by Vercel Cron instead.
if os.environ.get("VERCEL"):
    if "SMOG_DATABASE_URL" not in os.environ:
        # Ephemeral demo storage; /tmp on Vercel, $TMPDIR elsewhere.
        settings.database_url = f"sqlite:///{tempfile.gettempdir()}/smogsaathi.db"
    if "SMOG_SCHEDULER_ENABLED" not in os.environ:
        settings.scheduler_enabled = False
