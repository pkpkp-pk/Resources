from typing import TypedDict

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..context import build_air_context, evaluate_station, haversine_km, iso
from ..db import get_db
from ..models import Station

router = APIRouter(prefix="/v1/air", tags=["air"])


class LatestSummary(TypedDict):
    aqi: int | None
    aqi_category: str | None
    observed_at: str | None
    status: str


class StationSummary(TypedDict):
    id: str
    name: str
    city: str
    distance_km: float
    latest: LatestSummary | None


@router.get("/current")
def current(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    station_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """Return current air, weather, and freshness for coordinates or a station."""
    ctx = build_air_context(db, lat, lon, station_id)
    return ctx.public()


@router.get("/stations")
def stations(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    radius: float = Query(20, gt=0, le=200),
    db: Session = Depends(get_db),
) -> dict:
    """List active stations within radius with their latest usable AQI summary.

    Uses the same shared evaluator as /current: identical reliability status,
    plausibility, ancient-reading and computed-AQI behaviour (no drift).
    """
    result: list[StationSummary] = []
    for station in db.query(Station).filter(Station.active.is_(True)).all():
        distance = haversine_km(lat, lon, station.lat, station.lon)
        if distance > radius:
            continue
        ctx = evaluate_station(db, station, distance)
        latest: LatestSummary | None = None
        if ctx.status != "Unavailable" and ctx.reading:
            latest = {
                "aqi": ctx.aqi,
                "aqi_category": ctx.category,
                "observed_at": iso(ctx.reading.observed_at),
                "status": ctx.status,
            }
        result.append(
            {
                "id": station.id,
                "name": station.name,
                "city": station.city,
                "distance_km": round(distance, 1),
                "latest": latest,
            }
        )
    result.sort(key=lambda s: s["distance_km"])
    return {"stations": result}
