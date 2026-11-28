from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..aqi import compute_aqi
from ..config import settings
from ..context import build_air_context, haversine_km, iso
from ..db import get_db
from ..models import Reading, Station
from ..reliability import POLLUTANTS, plausible_values, reading_status

router = APIRouter(prefix="/v1/air", tags=["air"])


@router.get("/current")
def current(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180),
            station_id: str | None = None, db: Session = Depends(get_db)):
    ctx = build_air_context(db, lat, lon, station_id)
    return ctx.public()


@router.get("/stations")
def stations(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180),
             radius: float = Query(20, gt=0, le=200), db: Session = Depends(get_db)):
    result = []
    for station in db.query(Station).filter(Station.active.is_(True)).all():
        distance = haversine_km(lat, lon, station.lat, station.lon)
        if distance > radius:
            continue
        reading = (db.query(Reading).filter_by(station_id=station.id)
                   .order_by(Reading.observed_at.desc()).first())
        latest = None
        if reading:
            raw = {p: getattr(reading, p) for p in POLLUTANTS}
            values, _ = plausible_values(raw)
            status = reading_status(values, reading.observed_at,
                                    freshness_hours=settings.freshness_threshold_hours)
            aqi, category = reading.aqi, reading.aqi_category
            if aqi is None and status != "Unavailable":
                computed = compute_aqi(values)
                if computed:
                    aqi, category = computed["aqi"], computed["aqi_category"]
            if status != "Unavailable":
                latest = {"aqi": round(aqi) if aqi is not None else None,
                          "aqi_category": category, "observed_at": iso(reading.observed_at),
                          "status": status}
        result.append({"id": station.id, "name": station.name, "city": station.city,
                       "distance_km": round(distance, 1), "latest": latest})
    result.sort(key=lambda s: s["distance_km"])
    return {"stations": result}
