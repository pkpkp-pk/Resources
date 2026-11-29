import os
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, Header
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..context import evaluate_station, iso
from ..db import get_db
from ..errors import api_error
from ..ingestion import ingest_once
from ..models import IngestionRun, Reading, Station

router = APIRouter(prefix="/v1/admin", tags=["admin"])
DEPENDENCY_TIMEOUT_SECONDS = 10.0
MILLISECONDS_PER_SECOND = 1000
RECENT_RUN_LIMIT = 10
HEALTH_WINDOW = timedelta(hours=24)


@router.get("/cron/ingest")
def cron_ingest(
    authorization: str | None = Header(None),
    x_admin_token: str | None = Header(None, alias="X-Admin-Token"),
) -> dict:
    """Vercel Cron target (serverless replacement for the worker scheduler).

    Vercel Cron sends Authorization: Bearer $CRON_SECRET. The admin token is
    accepted too for manual triggers. Ingestion is scheduled, never per user
    request (SRS 2.4).
    """
    secret = settings.cron_secret or os.environ.get("CRON_SECRET")
    authorised = (
        secret and authorization == f"Bearer {secret}"
    ) or x_admin_token == settings.admin_token
    if not authorised:
        raise api_error(403, "forbidden", "Cron secret or admin token required.")
    if not ingest_once():
        # Schedulers and monitors must see failure; cached readings remain.
        raise api_error(
            502,
            "ingestion_failed",
            "Ingestion failed; cached readings are preserved.",
            "Inspect /v1/admin/health recent_runs for the recorded error.",
        )
    return {"ingested": True, "provider": settings.data_provider}


def _timed(check: Callable[[], object]) -> dict:
    """Run a dependency check and return sanitized status, detail, and latency."""
    start = time.monotonic()
    try:
        detail = check()
        return {
            "status": "ok",
            "detail": detail,
            "latency_ms": round((time.monotonic() - start) * MILLISECONDS_PER_SECOND),
        }
    except Exception as exc:
        # Never leak request URLs (they may embed keys) or upstream bodies.
        if isinstance(exc, httpx.HTTPStatusError):
            detail = f"HTTP {exc.response.status_code}"
        else:
            detail = type(exc).__name__
        return {
            "status": "down",
            "detail": detail,
            "latency_ms": round((time.monotonic() - start) * MILLISECONDS_PER_SECOND),
        }


@router.get("/dependencies")
def dependencies(
    x_admin_token: str | None = Header(None, alias="X-Admin-Token"), db: Session = Depends(get_db)
) -> dict:
    """Live dependency checkups: database, Gemini, weather, OpenAQ."""
    if x_admin_token != settings.admin_token:
        raise api_error(403, "forbidden", "Admin token required.")
    result = {"database": _timed(lambda: db.execute(text("SELECT 1")).scalar())}

    api_key = settings.gemini_api_key
    if api_key:

        def check_gemini() -> str:
            """Verify the configured Gemini model is reachable with the API key."""
            response = httpx.get(
                f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}",
                headers={"x-goog-api-key": api_key},
                timeout=DEPENDENCY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return f"model {settings.gemini_model} reachable, key valid"

        result["gemini"] = _timed(check_gemini)
    else:
        result["gemini"] = {
            "status": "not_configured",
            "detail": "SMOG_GEMINI_API_KEY unset; template fallback active",
        }

    def check_weather() -> str:
        """Verify Open-Meteo and return a compact Delhi weather reading."""
        response = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": 28.6139, "longitude": 77.209, "current": "temperature_2m"},
            timeout=DEPENDENCY_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return f"Delhi temp {response.json()['current']['temperature_2m']}C"

    result["weather_open_meteo"] = _timed(check_weather)

    if settings.data_provider == "openaq":

        def check_openaq() -> str:
            """Verify OpenAQ v3 reachability with optional authentication."""
            headers = {"X-API-Key": settings.openaq_api_key} if settings.openaq_api_key else {}
            response = httpx.get(
                "https://api.openaq.org/v3/locations",
                params={"limit": 1},
                headers=headers,
                timeout=DEPENDENCY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return "OpenAQ v3 reachable"

        result["openaq"] = _timed(check_openaq)
    else:
        result["openaq"] = {"status": "not_configured", "detail": "provider is fixture"}
    return result


@router.get("/health")
def health(
    x_admin_token: str | None = Header(None, alias="X-Admin-Token"), db: Session = Depends(get_db)
) -> dict:
    """Summarize station status and recent ingestion for administrators."""
    if x_admin_token != settings.admin_token:
        raise api_error(403, "forbidden", "Admin token required.")
    stations = db.query(Station).all()
    status_counts = {"Reliable": 0, "Delayed": 0, "Incomplete": 0, "Unavailable": 0}
    for station in stations:
        # Shared evaluator: admin counts match /air/current exactly.
        status_counts[evaluate_station(db, station, None).status] += 1
    last_run = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).first()
    recent = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(10).all()
    since = datetime.now(UTC) - timedelta(hours=24)
    return {
        "provider": settings.data_provider,
        "stations_total": len(stations),
        "readings_24h": db.query(Reading).filter(Reading.ingested_at >= since).count(),
        "status_counts": status_counts,
        "last_ingestion_at": iso(last_run.started_at) if last_run else None,
        "recent_runs": [
            {
                "started_at": iso(r.started_at),
                "provider": r.provider,
                "stations_ok": r.stations_ok,
                "stations_failed": r.stations_failed,
                "error": r.error,
            }
            for r in recent
        ],
    }
