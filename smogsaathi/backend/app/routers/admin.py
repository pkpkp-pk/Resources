from datetime import datetime, timedelta, timezone

import os
import time

import httpx
from fastapi import APIRouter, Depends, Header
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..context import iso
from ..db import get_db
from ..errors import api_error
from ..ingestion import ingest_once
from ..models import IngestionRun, Reading, Station
from ..reliability import POLLUTANTS, reading_status

router = APIRouter(prefix="/v1/admin", tags=["admin"])


@router.get("/cron/ingest")
def cron_ingest(authorization: str | None = Header(None),
                x_admin_token: str | None = Header(None, alias="X-Admin-Token")):
    """Vercel Cron target (serverless replacement for the worker scheduler).

    Vercel Cron sends Authorization: Bearer $CRON_SECRET. The admin token is
    accepted too for manual triggers. Ingestion is scheduled, never per user
    request (SRS 2.4).
    """
    secret = settings.cron_secret or os.environ.get("CRON_SECRET")
    authorised = (secret and authorization == f"Bearer {secret}") or x_admin_token == settings.admin_token
    if not authorised:
        raise api_error(403, "forbidden", "Cron secret or admin token required.")
    ingest_once()
    return {"ingested": True, "provider": settings.data_provider}


def _timed(check):
    start = time.monotonic()
    try:
        detail = check()
        return {"status": "ok", "detail": detail,
                "latency_ms": round((time.monotonic() - start) * 1000)}
    except Exception as exc:
        # Never leak request URLs (they may embed keys) or upstream bodies.
        if isinstance(exc, httpx.HTTPStatusError):
            detail = f"HTTP {exc.response.status_code}"
        else:
            detail = type(exc).__name__
        return {"status": "down", "detail": detail,
                "latency_ms": round((time.monotonic() - start) * 1000)}


@router.get("/dependencies")
def dependencies(x_admin_token: str | None = Header(None, alias="X-Admin-Token"),
                 db: Session = Depends(get_db)):
    """Live dependency checkups: database, Gemini, weather, OpenAQ."""
    if x_admin_token != settings.admin_token:
        raise api_error(403, "forbidden", "Admin token required.")
    result = {"database": _timed(lambda: db.execute(text("SELECT 1")).scalar())}

    if settings.gemini_api_key:
        def check_gemini():
            response = httpx.get(
                f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}",
                headers={"x-goog-api-key": settings.gemini_api_key}, timeout=10.0)
            response.raise_for_status()
            return f"model {settings.gemini_model} reachable, key valid"
        result["gemini"] = _timed(check_gemini)
    else:
        result["gemini"] = {"status": "not_configured",
                            "detail": "SMOG_GEMINI_API_KEY unset; template fallback active"}

    def check_weather():
        response = httpx.get("https://api.open-meteo.com/v1/forecast",
                             params={"latitude": 28.6139, "longitude": 77.209,
                                     "current": "temperature_2m"}, timeout=10.0)
        response.raise_for_status()
        return f"Delhi temp {response.json()['current']['temperature_2m']}C"
    result["weather_open_meteo"] = _timed(check_weather)

    if settings.data_provider == "openaq":
        def check_openaq():
            headers = {"X-API-Key": settings.openaq_api_key} if settings.openaq_api_key else {}
            response = httpx.get("https://api.openaq.org/v3/locations",
                                 params={"limit": 1}, headers=headers, timeout=10.0)
            response.raise_for_status()
            return "OpenAQ v3 reachable"
        result["openaq"] = _timed(check_openaq)
    else:
        result["openaq"] = {"status": "not_configured", "detail": "provider is fixture"}
    return result


@router.get("/health")
def health(x_admin_token: str | None = Header(None, alias="X-Admin-Token"),
           db: Session = Depends(get_db)):
    if x_admin_token != settings.admin_token:
        raise api_error(403, "forbidden", "Admin token required.")
    stations = db.query(Station).all()
    status_counts = {"Reliable": 0, "Delayed": 0, "Incomplete": 0, "Unavailable": 0}
    for station in stations:
        reading = (db.query(Reading).filter_by(station_id=station.id)
                   .order_by(Reading.observed_at.desc()).first())
        values = {p: getattr(reading, p) for p in POLLUTANTS} if reading else None
        status = reading_status(values, reading.observed_at if reading else None,
                                freshness_hours=settings.freshness_threshold_hours)
        status_counts[status] += 1
    last_run = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).first()
    recent = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(10).all()
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    return {"provider": settings.data_provider,
            "stations_total": len(stations),
            "readings_24h": db.query(Reading).filter(Reading.ingested_at >= since).count(),
            "status_counts": status_counts,
            "last_ingestion_at": iso(last_run.started_at) if last_run else None,
            "recent_runs": [{"started_at": iso(r.started_at), "provider": r.provider,
                             "stations_ok": r.stations_ok, "stations_failed": r.stations_failed,
                             "error": r.error} for r in recent]}
