from datetime import datetime, timedelta, timezone

import os

from fastapi import APIRouter, Depends, Header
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
