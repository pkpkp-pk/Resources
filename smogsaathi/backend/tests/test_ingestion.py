"""OpenAQ v3 parsing regression tests.

Production bug: /latest results have no `parameter` object; metadata comes
from location['sensors'] keyed by sensorsId. The old parser read
result['parameter'], skipped every value and wrote zero readings.
"""

from datetime import UTC, datetime

import pytest

from app.db import SessionLocal
from app.ingestion import OpenAQProvider
from app.models import Reading

NOW_ISO = datetime.now(UTC).isoformat()  # relative to now: never goes ancient

LOCATION = {
    "id": 999,
    "name": "Test Station",
    "_city": "Delhi",
    "coordinates": {"latitude": 28.6, "longitude": 77.2},
    "sensors": [
        {"id": 11, "parameter": {"name": "pm25", "units": "µg/m³"}},
        {"id": 12, "parameter": {"name": "pm10", "units": "µg/m³"}},
        {"id": 13, "parameter": {"name": "no2", "units": "µg/m³"}},
        {"id": 14, "parameter": {"name": "co", "units": "ppm"}},  # wrong unit: skip
        {"id": 15, "parameter": {"name": "pm1", "units": "µg/m³"}},  # unused pollutant
    ],
}

LATEST = {
    "results": [
        {"sensorsId": 11, "value": 120.5, "datetime": {"utc": NOW_ISO}},
        {"sensorsId": 12, "value": 210.0, "datetime": {"utc": NOW_ISO}},
        {"sensorsId": 13, "value": 44.0, "datetime": {"utc": NOW_ISO}},
        {"sensorsId": 14, "value": 1.2, "datetime": {"utc": NOW_ISO}},
        {"sensorsId": 15, "value": 80.0, "datetime": {"utc": NOW_ISO}},
    ]
}


@pytest.fixture
def provider(monkeypatch):
    p = OpenAQProvider()
    monkeypatch.setattr(p, "_get", lambda path, **params: LATEST)
    monkeypatch.setattr(p, "_sync_weather", lambda db, station: None)
    return p


def test_latest_parsed_via_sensor_metadata(provider):
    db = SessionLocal()
    try:
        assert provider._sync_location(db, LOCATION) is True
        db.commit()
        reading = db.query(Reading).filter_by(station_id="openaq-999").one()
        assert reading.pm25 == 120.5
        assert reading.pm10 == 210.0
        assert reading.no2 == 44.0
        assert reading.co is None  # ppm rejected, never converted by guessing
        assert reading.observed_at is not None  # sqlite returns naive datetimes
        assert reading.source == "openaq"
    finally:
        db.close()


def test_no_usable_values_writes_nothing(provider, monkeypatch):
    monkeypatch.setattr(
        provider,
        "_get",
        lambda path, **params: {
            "results": [{"sensorsId": 14, "value": 1.2, "datetime": {"utc": NOW_ISO}}]
        },
    )
    db = SessionLocal()
    try:
        location = {**LOCATION, "id": 1000}
        assert provider._sync_location(db, location) is False
        db.commit()
        assert db.query(Reading).filter_by(station_id="openaq-1000").count() == 0
    finally:
        db.close()
