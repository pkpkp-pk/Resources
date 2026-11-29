"""Environmental data layer (SRS 3.1, 4.3, 5.1).

Only this module talks to upstream providers. One provider per deployment:
  fixture — recorded sample replay for offline development (labelled 'fixture')
  openaq  — live OpenAQ v3 ingestion; AQI computed by our CPCB calculator and
            labelled 'computed' (CPCB programmatic access is an open question,
            SRS 10.3; OpenAQ is the defined fallback)
Weather comes from Open-Meteo (no key required) for live mode.

Scheduled every 15 minutes (NFR-004). Retries with backoff (FR-024); on failure
the last cached reading remains and ages into Delayed at serve time. Raw
payloads are purged after 30 days (DR-003) and recommendation logs after 90
days (NFR-012) — retention runs even when the provider fails.
"""

import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol, TypeVar, cast

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from .config import settings
from .db import SessionLocal
from .models import IngestionRun, Reading, RecommendationLog, Station, WeatherObs

log = logging.getLogger("smogsaathi.ingestion")
FIXTURE_PATH = Path(__file__).parent / "data" / "fixture_delhi.json"

# Demo discovery centres for OpenAQ station discovery.
DISCOVERY_CENTRES = [
    ("Delhi", 28.6139, 77.2090),
    ("Gurugram", 28.4595, 77.0266),
    ("Noida", 28.5355, 77.3910),
]

OPENAQ_PARAMETERS = {
    "pm25": "pm25",
    "pm10": "pm10",
    "no2": "no2",
    "so2": "so2",
    "co": "co",
    "o3": "o3",
}
MASS_UNITS = {"µg/m³", "ug/m3", "µg/m3"}
RETRY_ATTEMPTS = 3
RETRY_BACKOFF_BASE_SECONDS = 1.0
RETRY_BACKOFF_MULTIPLIER = 2
OPENAQ_TIMEOUT_SECONDS = 30.0
WEATHER_TIMEOUT_SECONDS = 20.0
OPENAQ_DISCOVERY_RADIUS_METRES = 25_000
OPENAQ_DISCOVERY_LIMIT = 100
SAME_CYCLE_MAX_AGE = timedelta(hours=1)
RAW_PAYLOAD_RETENTION_DAYS = 30
RECOMMENDATION_LOG_RETENTION_DAYS = 90

T = TypeVar("T")


def _retry(
    call: Callable[[], T],
    attempts: int = RETRY_ATTEMPTS,
    base_delay: float = RETRY_BACKOFF_BASE_SECONDS,
) -> T | None:
    """Retry upstream HTTP failures with exponential backoff."""
    for attempt in range(attempts):
        try:
            return call()
        except httpx.HTTPError as exc:
            if attempt == attempts - 1:
                raise
            delay = base_delay * (RETRY_BACKOFF_MULTIPLIER**attempt)
            log.warning("upstream error %s; retrying in %.1fs", exc, delay)
            time.sleep(delay)
    return None


class FixtureProvider:
    """Replay the recorded fixture into station, reading, and weather tables."""

    name = "fixture"

    def sync(self, db: Session) -> tuple[int, int]:
        """Replay or discover readings; return (usable, failed) station counts."""
        spec = json.loads(FIXTURE_PATH.read_text())
        now = datetime.now(UTC)
        ok = 0
        for s in spec["stations"]:
            station = db.get(Station, s["id"])
            if not station:
                station = Station(
                    id=s["id"],
                    name=s["name"],
                    city=s["city"],
                    lat=s["lat"],
                    lon=s["lon"],
                    source="fixture",
                )
                db.add(station)
            observed = now - timedelta(hours=s["age_hours"])
            values = s["reading"]
            db.add(
                Reading(
                    station_id=station.id,
                    observed_at=observed,
                    ingested_at=now,
                    **values,
                    aqi=None,
                    source="fixture",
                    raw_payload=s,
                )
            )
            w = s.get("weather")
            if w:
                db.add(WeatherObs(area=station.city, observed_at=observed, source="fixture", **w))
            ok += 1
        return ok, 0


def _upsert_openaq_station(db: Session, loc: dict) -> Station:
    """Create the station row if new; flush before any reading references it."""
    station_id = f"openaq-{loc['id']}"
    station = db.get(Station, station_id)
    if station:
        return station
    coords = loc.get("coordinates") or {}
    station = Station(
        id=station_id,
        name=loc.get("name", station_id),
        city=loc["_city"],
        lat=coords.get("latitude", 0.0),
        lon=coords.get("longitude", 0.0),
        source="openaq",
    )
    db.add(station)
    db.flush()
    return station


def _parse_openaq_sample(result: dict, sensors: dict) -> tuple[str, float, datetime] | None:
    """Validate one /latest result into (pollutant, value, observed_at).

    Returns None for unusable entries (unknown parameter, wrong unit, missing
    value or timestamp). Invalid timestamp strings raise ValueError on purpose:
    sync() counts that as a location failure rather than silently dropping data.
    """
    if not isinstance(result, dict):
        return None
    param = sensors.get(result.get("sensorsId")) or {}
    name = param.get("name")
    units = param.get("units")
    value = result.get("value")
    if name not in OPENAQ_PARAMETERS or value is None:
        return None
    if name == "co":
        if units not in {"mg/m3", "mg/m³"}:
            return None  # never guess unit conversions
    elif units not in MASS_UNITS:
        return None
    date = result.get("datetime") or result.get("date") or {}
    if not isinstance(date, dict) or not date.get("utc"):
        return None  # a value without its own timestamp is never relabelled
    ts = datetime.fromisoformat(str(date["utc"]).replace("Z", "+00:00"))
    return name, float(value), ts


def _collect_openaq_samples(loc: dict, latest: dict) -> dict[str, tuple[float, datetime]]:
    """Map sensor metadata and parse results; last sample per pollutant wins."""
    if not isinstance(latest, dict):
        raise ValueError("unexpected OpenAQ latest response shape")
    results = latest.get("results")
    if not isinstance(results, list):
        raise ValueError("OpenAQ latest response has no results list")
    sensors = {
        s.get("id"): (s.get("parameter") or {})
        for s in loc.get("sensors", [])
        if isinstance(s, dict)
    }
    samples: dict[str, tuple[float, datetime]] = {}
    for result in results:
        parsed = _parse_openaq_sample(result, sensors)
        if parsed:
            name, value, ts = parsed
            samples[name] = (value, ts)
    return samples


def _select_current_reading(
    samples: dict[str, tuple[float, datetime]],
) -> tuple[datetime, dict[str, float | None]] | None:
    """Pick the newest sample time and keep only same-cycle (<=1 h) values.

    Pollutants observed at different times never share one timestamp: older
    values are excluded, not re-dated. Ancient readings are rejected outright.
    """
    if not samples:
        return None
    observed = max(ts for _, ts in samples.values())
    cutoff = datetime.now(UTC) - timedelta(hours=settings.max_reading_age_hours)
    if observed < cutoff:
        return None  # ancient station history is not current air quality
    current = {p: v for p, (v, ts) in samples.items() if observed - ts <= SAME_CYCLE_MAX_AGE}
    return observed, {p: current.get(p) for p in OPENAQ_PARAMETERS}


class OpenAQProvider:
    """Live OpenAQ v3 provider with CPCB-method computed AQI downstream."""

    name = "openaq"
    base = "https://api.openaq.org/v3"

    def __init__(self) -> None:
        """Configure OpenAQ authentication headers from settings."""
        self.headers = {"X-API-Key": settings.openaq_api_key} if settings.openaq_api_key else {}

    def _get(self, path: str, **params: str | int | float | bool | None) -> dict:
        """Fetch and decode an OpenAQ path with retry and authentication."""

        def call() -> dict:
            """Perform one upstream request and return its JSON object."""
            response = httpx.get(
                f"{self.base}{path}",
                params=params,
                headers=self.headers,
                timeout=OPENAQ_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("unexpected OpenAQ response shape")
            return payload

        return cast(dict, _retry(call))  # positive attempts: success or raise

    def sync(self, db: Session) -> tuple[int, int]:
        """Discover deduplicated locations; count usable and failed syncs."""
        ok = failed = 0
        locations: dict[int, dict] = {}
        for city, lat, lon in DISCOVERY_CENTRES:
            data = self._get(
                "/locations",
                coordinates=f"{lat},{lon}",
                radius=OPENAQ_DISCOVERY_RADIUS_METRES,
                limit=OPENAQ_DISCOVERY_LIMIT,
            )
            for loc in data.get("results", []):
                loc["_city"] = city
                locations[loc["id"]] = loc
        for loc in locations.values():
            try:
                if self._sync_location(db, loc):
                    ok += 1  # ok = locations that produced a usable reading
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                failed += 1
                log.warning("location %s failed: %s", loc.get("id"), exc)
        return ok, failed

    def _sync_location(self, db: Session, loc: dict) -> bool:
        """Persist one location's current reading and weather when usable.

        Idempotent per (station_id, observed_at): an unchanged poll updates the
        existing row instead of inserting a duplicate.
        """
        station = _upsert_openaq_station(db, loc)
        latest = self._get(f"/locations/{loc['id']}/latest")
        samples = _collect_openaq_samples(loc, latest)
        selected = _select_current_reading(samples)
        if not selected:
            return False  # nothing usable; keep cached data, never invent values
        observed, values = selected
        existing = db.query(Reading).filter_by(station_id=station.id, observed_at=observed).first()
        if existing:
            for pollutant, value in values.items():
                setattr(existing, pollutant, value)
            existing.raw_payload = latest
            existing.ingested_at = datetime.now(UTC)
        else:
            db.add(
                Reading(
                    station_id=station.id,
                    observed_at=observed,
                    ingested_at=datetime.now(UTC),
                    **values,
                    aqi=None,
                    source="openaq",
                    raw_payload=latest,
                )
            )
        self._sync_weather(db, station)
        return True

    def _sync_weather(self, db: Session, station: Station) -> None:
        """Fetch and store current weather; cached value remains on failure."""

        def call() -> dict:
            """Perform one upstream request and return its JSON object."""
            response = httpx.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": station.lat,
                    "longitude": station.lon,
                    "current": "temperature_2m,relative_humidity_2m,weather_code",
                },
                timeout=WEATHER_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("unexpected Open-Meteo response shape")
            return payload

        try:
            data = _retry(call)
            if not isinstance(data, dict):
                raise ValueError("weather response missing")
            current = data["current"]
            db.add(
                WeatherObs(
                    area=station.city,
                    observed_at=datetime.fromisoformat(current["time"]).replace(tzinfo=UTC),
                    temp_c=current.get("temperature_2m"),
                    humidity_pct=current.get("relative_humidity_2m"),
                    condition=f"WMO code {current.get('weather_code')}",
                    source="open-meteo",
                )
            )
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
            log.warning("weather failed for %s: %s", station.city, exc)  # cached value remains


class Provider(Protocol):
    def sync(self, db: Session) -> tuple[int, int]:
        """Synchronize stations and readings; return (usable, failed) counts."""
        ...


PROVIDERS: dict[str, type[Provider]] = {"fixture": FixtureProvider, "openaq": OpenAQProvider}


def _purge_retention() -> None:
    """Enforce retention in an independent transaction (DR-003, NFR-012).

    Runs even when the provider fails: an upstream outage must not extend the
    lifetime of raw payloads or question history.
    """
    db = SessionLocal()
    try:
        cutoff = datetime.now(UTC) - timedelta(days=RAW_PAYLOAD_RETENTION_DAYS)
        db.query(Reading).filter(Reading.ingested_at < cutoff).update({"raw_payload": None})
        log_cutoff = datetime.now(UTC) - timedelta(days=RECOMMENDATION_LOG_RETENTION_DAYS)
        db.query(RecommendationLog).filter(RecommendationLog.created_at < log_cutoff).delete()
        db.commit()
    except Exception as exc:
        db.rollback()
        log.error("retention cleanup failed: %s", type(exc).__name__)
    finally:
        db.close()


def ingest_once() -> bool:
    """Run one ingestion cycle; record the run; always enforce retention.

    Returns True on provider success. Cached readings are preserved on failure.
    """
    db = SessionLocal()
    run = IngestionRun(provider=settings.data_provider)
    success = False
    try:
        db.add(run)
        provider = PROVIDERS[settings.data_provider]()
        ok, failed = provider.sync(db)
        run.stations_ok, run.stations_failed = ok, failed
        db.commit()
        success = True
        log.info("ingestion ok=%d failed=%d", ok, failed)
    except Exception as exc:  # upstream fully down: cached readings remain
        db.rollback()
        run.error = str(exc)[:500]
        log.error("ingestion failed: %s", exc)
    finally:
        run.finished_at = datetime.now(UTC)
        try:
            db.add(run)
            db.commit()
        except Exception:
            db.rollback()
        db.close()
    _purge_retention()
    return success


def start_scheduler() -> BackgroundScheduler:
    """Start and return the background scheduler for periodic ingestion."""
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        ingest_once,
        "interval",
        minutes=settings.ingestion_interval_minutes,
        next_run_time=datetime.now(UTC),
        id="ingest",
    )
    scheduler.start()
    return scheduler
