"""Environmental data layer (SRS 3.1, 4.3, 5.1).

Only this module talks to upstream providers. One provider per deployment:
  fixture — recorded sample replay for offline development (labelled 'fixture')
  openaq  — live OpenAQ v3 ingestion; AQI computed by our CPCB calculator and
            labelled 'computed' (CPCB programmatic access is an open question,
            SRS 10.3; OpenAQ is the defined fallback)
Weather comes from Open-Meteo (no key required) for live mode.

Scheduled every 15 minutes (NFR-004). Retries with backoff (FR-024); on failure
the last cached reading remains and ages into Delayed at serve time. Raw
payloads are purged after 30 days (DR-003).
"""
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from .config import settings
from .db import SessionLocal
from .models import IngestionRun, Reading, RecommendationLog, Station, WeatherObs

log = logging.getLogger("smogsaathi.ingestion")
FIXTURE_PATH = Path(__file__).parent / "data" / "fixture_delhi.json"

# Demo discovery centres for OpenAQ station discovery.
DISCOVERY_CENTRES = [("Delhi", 28.6139, 77.2090), ("Gurugram", 28.4595, 77.0266),
                     ("Noida", 28.5355, 77.3910)]

OPENAQ_PARAMETERS = {"pm25": "pm25", "pm10": "pm10", "no2": "no2", "so2": "so2",
                     "co": "co", "o3": "o3"}
MASS_UNITS = {"µg/m³", "ug/m3", "µg/m3"}


def _retry(call, attempts: int = 3, base_delay: float = 1.0):
    for attempt in range(attempts):
        try:
            return call()
        except httpx.HTTPError as exc:
            if attempt == attempts - 1:
                raise
            delay = base_delay * (2 ** attempt)
            log.warning("upstream error %s; retrying in %.1fs", exc, delay)
            time.sleep(delay)


class FixtureProvider:
    name = "fixture"

    def sync(self, db: Session) -> tuple[int, int]:
        spec = json.loads(FIXTURE_PATH.read_text())
        now = datetime.now(timezone.utc)
        ok = 0
        for s in spec["stations"]:
            station = db.get(Station, s["id"])
            if not station:
                station = Station(id=s["id"], name=s["name"], city=s["city"],
                                  lat=s["lat"], lon=s["lon"], source="fixture")
                db.add(station)
            observed = now - timedelta(hours=s["age_hours"])
            values = s["reading"]
            db.add(Reading(station_id=station.id, observed_at=observed, ingested_at=now,
                           **values, aqi=None, source="fixture", raw_payload=s))
            w = s.get("weather")
            if w:
                db.add(WeatherObs(area=station.city, observed_at=observed, source="fixture", **w))
            ok += 1
        return ok, 0


class OpenAQProvider:
    name = "openaq"
    base = "https://api.openaq.org/v3"

    def __init__(self):
        self.headers = {"X-API-Key": settings.openaq_api_key} if settings.openaq_api_key else {}

    def _get(self, path: str, **params):
        def call():
            response = httpx.get(f"{self.base}{path}", params=params,
                                 headers=self.headers, timeout=30.0)
            response.raise_for_status()
            return response.json()
        return _retry(call)

    def sync(self, db: Session) -> tuple[int, int]:
        ok = failed = 0
        locations: dict[int, dict] = {}
        for city, lat, lon in DISCOVERY_CENTRES:
            data = self._get("/locations", coordinates=f"{lat},{lon}", radius=25000, limit=100)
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
        station_id = f"openaq-{loc['id']}"
        station = db.get(Station, station_id)
        coords = loc.get("coordinates") or {}
        if not station:
            station = Station(id=station_id, name=loc.get("name", station_id),
                              city=loc["_city"], lat=coords.get("latitude", 0.0),
                              lon=coords.get("longitude", 0.0), source="openaq")
            db.add(station)
            db.flush()
        latest = self._get(f"/locations/{loc['id']}/latest")
        # v3 /latest results carry only sensorsId + value + datetime; parameter
        # metadata (name, units) comes from the location's sensor list.
        sensors = {s.get("id"): (s.get("parameter") or {}) for s in loc.get("sensors", [])}
        samples: dict[str, tuple[float, datetime]] = {}
        for result in latest.get("results", []):
            param = sensors.get(result.get("sensorsId")) or {}
            name = param.get("name")
            units = param.get("units")
            value = result.get("value")
            if name not in OPENAQ_PARAMETERS or value is None:
                continue
            if name == "co":
                if units not in {"mg/m3", "mg/m³"}:
                    continue  # never guess unit conversions
            elif units not in MASS_UNITS:
                continue
            date = ((result.get("datetime") or result.get("date") or {}).get("utc"))
            if not date:
                continue  # a value without its own timestamp is never relabelled
            ts = datetime.fromisoformat(date.replace("Z", "+00:00"))
            samples[name] = (float(value), ts)
        if not samples:
            return False  # nothing usable; keep cached data, never invent values
        # Pollutants observed at different times must not share one timestamp:
        # observed_at = newest sample; only same-cycle values (within 1 h) are
        # stored under it. Older values are excluded, never re-dated.
        observed = max(ts for _, ts in samples.values())
        current = {p: v for p, (v, ts) in samples.items()
                   if observed - ts <= timedelta(hours=1)}
        cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.max_reading_age_hours)
        if observed < cutoff:
            return False  # ancient station history is not current air quality
        values = {p: current.get(p) for p in OPENAQ_PARAMETERS}
        db.add(Reading(station_id=station.id, observed_at=observed,
                       ingested_at=datetime.now(timezone.utc), **values,
                       aqi=None, source="openaq", raw_payload=latest))
        self._sync_weather(db, station)
        return True

    def _sync_weather(self, db: Session, station: Station) -> None:
        def call():
            response = httpx.get(
                "https://api.open-meteo.com/v1/forecast",
                params={"latitude": station.lat, "longitude": station.lon,
                        "current": "temperature_2m,relative_humidity_2m,weather_code"},
                timeout=20.0)
            response.raise_for_status()
            return response.json()
        try:
            data = _retry(call)
            current = data["current"]
            db.add(WeatherObs(area=station.city,
                              observed_at=datetime.fromisoformat(current["time"]).replace(tzinfo=timezone.utc),
                              temp_c=current.get("temperature_2m"),
                              humidity_pct=current.get("relative_humidity_2m"),
                              condition=f"WMO code {current.get('weather_code')}",
                              source="open-meteo"))
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            log.warning("weather failed for %s: %s", station.city, exc)  # cached value remains


PROVIDERS = {"fixture": FixtureProvider, "openaq": OpenAQProvider}


def ingest_once() -> None:
    db = SessionLocal()
    run = IngestionRun(provider=settings.data_provider)
    db.add(run)
    try:
        provider = PROVIDERS[settings.data_provider]()
        ok, failed = provider.sync(db)
        run.stations_ok, run.stations_failed = ok, failed
        # DR-003: raw upstream payloads retained 30 days, then deleted.
        cutoff = datetime.now(timezone.utc) - timedelta(days=30)
        db.query(Reading).filter(Reading.ingested_at < cutoff).update({"raw_payload": None})
        # NFR-012: question/recommendation logs retained at most 90 days.
        log_cutoff = datetime.now(timezone.utc) - timedelta(days=90)
        db.query(RecommendationLog).filter(RecommendationLog.created_at < log_cutoff).delete()
        db.commit()
        log.info("ingestion ok=%d failed=%d", ok, failed)
    except Exception as exc:  # upstream fully down: cached readings remain
        db.rollback()
        run.error = str(exc)
        try:
            db.add(run)
            db.commit()
        except Exception:
            db.rollback()
        log.error("ingestion failed: %s", exc)
    finally:
        run.finished_at = datetime.now(timezone.utc)
        try:
            db.merge(run)
            db.commit()
        except Exception:
            db.rollback()
        db.close()


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    scheduler.add_job(ingest_once, "interval", minutes=settings.ingestion_interval_minutes,
                      next_run_time=datetime.now(timezone.utc), id="ingest")
    scheduler.start()
    return scheduler
