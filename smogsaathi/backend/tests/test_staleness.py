"""Ancient-reading guards: years-old OpenAQ history is not current air quality."""

from datetime import UTC, datetime, timedelta

from app.context import build_air_context
from app.db import SessionLocal
from app.ingestion import OpenAQProvider
from app.models import Reading, Station

FULL = {"pm25": 100.0, "pm10": 180.0, "no2": 40.0, "so2": 10.0, "co": 1.0, "o3": 30.0}


def _station(db, sid, lat=28.61, lon=77.21):
    db.add(Station(id=sid, name=sid, city="Delhi", lat=lat, lon=lon, source="openaq"))


def _reading(db, sid, age):
    db.add(Reading(station_id=sid, observed_at=datetime.now(UTC) - age, source="openaq", **FULL))


def test_ancient_reading_is_unavailable_not_delayed():
    db = SessionLocal()
    try:
        _station(db, "old-station")
        _reading(db, "old-station", timedelta(days=365 * 3))
        db.commit()
        ctx = build_air_context(db, station_id="old-station")
        assert ctx.status == "Unavailable"
        assert ctx.public()["reading"] is None
    finally:
        db.close()


def test_nearest_selection_prefers_fresh_over_closer_ancient():
    db = SessionLocal()
    try:
        # Unique area far from fixture stations: no cross-test interference.
        _station(db, "ancient-close", lat=26.0100, lon=76.0100)  # closest
        _station(db, "fresh-far", lat=26.0200, lon=76.0200)  # ~1.5 km away
        _reading(db, "ancient-close", timedelta(days=800))
        _reading(db, "fresh-far", timedelta(minutes=30))
        db.commit()
        ctx = build_air_context(db, lat=26.01, lon=76.01)
        assert ctx.station.id == "fresh-far"
        assert ctx.status == "Reliable"
    finally:
        db.close()


def test_ingestion_skips_ancient_upstream_reading(monkeypatch):
    provider = OpenAQProvider()
    monkeypatch.setattr(
        provider,
        "_get",
        lambda path, **params: {
            "results": [
                {"sensorsId": 11, "value": 120.5, "datetime": {"utc": "2022-10-31T02:00:00Z"}}
            ]
        },
    )
    monkeypatch.setattr(provider, "_sync_weather", lambda db, station: None)
    location = {
        "id": 2022,
        "name": "Ancient",
        "_city": "Delhi",
        "coordinates": {"latitude": 28.6, "longitude": 77.2},
        "sensors": [{"id": 11, "parameter": {"name": "pm25", "units": "µg/m³"}}],
    }
    db = SessionLocal()
    try:
        assert provider._sync_location(db, location) is False
        db.commit()
        assert db.query(Reading).filter_by(station_id="openaq-2022").count() == 0
    finally:
        db.close()
