"""Build the typed, validated context every decision layer uses (SRS 8.3 step 2)."""

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from .aqi import category_for, compute_aqi
from .config import settings
from .models import Profile, Reading, Station, User, WeatherObs
from .reliability import POLLUTANTS, age_minutes, plausible_values, reading_status
from .rules import RuleContext

OPEN_MODES = {"walk", "cycle", "two_wheeler"}
EARTH_RADIUS_KM = 6371.0


def utcnow() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


def iso(dt: datetime | None) -> str | None:
    """Convert a datetime to ISO 8601, treating naive values as UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two decimal-degree coordinates."""
    r = EARTH_RADIUS_KM
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def latest_reading(db: Session, station_id: str) -> Reading | None:
    """Return the station's newest reading, or None."""
    return (
        db.query(Reading)
        .filter_by(station_id=station_id)
        .order_by(Reading.observed_at.desc())
        .first()
    )


@dataclass
class AirContext:
    station: Station | None = None
    reading: Reading | None = None
    values: dict[str, float] = field(default_factory=dict)
    flagged: list[str] = field(default_factory=list)
    status: str = "Unavailable"
    aqi: int | None = None
    category: str | None = None
    aqi_origin: str = "official"
    dominant: str | None = None
    distance_km: float | None = None
    weather: WeatherObs | None = None

    def data_status(self) -> dict:
        """Return API freshness metadata for the current reading."""
        observed = self.reading.observed_at if self.reading else None
        return {
            "status": self.status,
            "as_of": iso(observed),
            "age_minutes": age_minutes(observed),
            "freshness_threshold_hours": settings.freshness_threshold_hours,
        }

    def reading_public(self) -> dict | None:
        """Return the public reading payload, hiding unavailable numeric data."""
        if not self.reading or self.status == "Unavailable":
            return None
        return {
            "aqi": self.aqi,
            "aqi_category": self.category,
            "aqi_origin": self.aqi_origin,
            "dominant_pollutant": self.dominant,
            **{p: self.values.get(p) for p in POLLUTANTS},
            "observed_at": iso(self.reading.observed_at),
            "source": self.reading.source,
        }

    def public(self) -> dict:
        """Return public station, reading, weather, freshness, and notice data."""
        return {
            "data_status": self.data_status(),
            "station": (
                {
                    "id": self.station.id,
                    "name": self.station.name,
                    "city": self.station.city,
                    "distance_km": round(self.distance_km, 1)
                    if self.distance_km is not None
                    else None,
                    "source": self.station.source,
                }
                if self.station
                else None
            ),
            "reading": self.reading_public(),
            "weather": (
                {
                    "temp_c": self.weather.temp_c,
                    "humidity_pct": self.weather.humidity_pct,
                    "condition": self.weather.condition,
                    "observed_at": iso(self.weather.observed_at),
                    "source": self.weather.source,
                }
                if self.weather
                else None
            ),
            "notices": ["not_personal_exposure"],
        }

    def snapshot(self) -> dict:
        """Return the context snapshot used for grounding and audit logs."""
        return {
            "station_id": self.station.id if self.station else None,
            "station_name": self.station.name if self.station else None,
            "aqi": self.aqi,
            "aqi_category": self.category,
            "aqi_origin": self.aqi_origin,
            "dominant_pollutant": self.dominant,
            "values": self.values,
            "status": self.status,
            "observed_at": iso(self.reading.observed_at) if self.reading else None,
            "source": self.reading.source if self.reading else None,
            "distance_km": self.distance_km,
        }


def build_air_context(
    db: Session, lat: float | None = None, lon: float | None = None, station_id: str | None = None
) -> AirContext:
    """Select the nearest usable station, retaining the nearest unusable fallback."""
    if station_id:
        station = db.get(Station, station_id)
        if not station:
            return AirContext()
        distance = (
            haversine_km(lat, lon, station.lat, station.lon)
            if lat is not None and lon is not None
            else None
        )
        return evaluate_station(db, station, distance)
    if lat is None or lon is None:
        return AirContext()
    stations = (
        db.query(Station)
        .filter(Station.active.is_(True))
        .join(Reading, Reading.station_id == Station.id)
        .filter(
            Reading.observed_at
            >= datetime.now(UTC) - timedelta(hours=settings.max_reading_age_hours)
        )
        .distinct()
        .all()
    )
    if not stations:
        return AirContext()
    # Nearest USABLE station (FR-010): a closer station whose values all fail
    # plausibility must not hide a usable station slightly farther away.
    stations.sort(key=lambda s: haversine_km(lat, lon, s.lat, s.lon))
    nearest_unusable: AirContext | None = None
    for station in stations:
        ctx = evaluate_station(db, station, haversine_km(lat, lon, station.lat, station.lon))
        if ctx.status != "Unavailable":
            return ctx
        if nearest_unusable is None:
            nearest_unusable = ctx
    return nearest_unusable or AirContext()


def evaluate_station(db: Session, station: Station, distance_km: float | None) -> AirContext:
    """Validate one station's latest reading and derive its AQI context.

    Shared by current-air, station-list, and admin-health paths so reliability
    status, plausibility, ancient-reading and computed-AQI rules never drift.
    """
    ctx = AirContext(station=station, distance_km=distance_km)
    reading = latest_reading(db, station.id)
    if not reading:
        return ctx
    ctx.reading = reading
    observed = reading.observed_at
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=UTC)
    if observed < utcnow() - timedelta(hours=settings.max_reading_age_hours):
        # Beyond the Delayed range: ancient data gets no numeric advice (FR-025).
        ctx.status = "Unavailable"
        return ctx
    previous = (
        db.query(Reading)
        .filter(Reading.station_id == station.id, Reading.observed_at < reading.observed_at)
        .order_by(Reading.observed_at.desc())
        .first()
    )
    raw = {p: getattr(reading, p) for p in POLLUTANTS}
    prev = {p: getattr(previous, p) for p in POLLUTANTS} if previous else None
    ctx.values, ctx.flagged = plausible_values(raw, prev)
    ctx.status = reading_status(
        ctx.values, reading.observed_at, freshness_hours=settings.freshness_threshold_hours
    )
    if ctx.status == "Unavailable":
        return ctx
    if reading.aqi is not None:
        ctx.aqi = round(reading.aqi)
        ctx.category = reading.aqi_category or category_for(ctx.aqi)
        ctx.aqi_origin = "official"
        ctx.dominant = reading.dominant_pollutant
    elif ctx.status in {"Reliable", "Delayed"}:
        # Computed AQI requires the minimum pollutant set (SRS 8.1/8.2);
        # Incomplete readings never get a computed number.
        computed = compute_aqi(ctx.values)
        if computed:
            ctx.aqi = computed["aqi"]
            ctx.category = computed["aqi_category"]
            ctx.dominant = computed["dominant_pollutant"]
            ctx.aqi_origin = "computed"
    ctx.weather = (
        db.query(WeatherObs)
        .filter_by(area=station.city)
        .order_by(WeatherObs.observed_at.desc())
        .first()
    )
    return ctx


def rule_context_snapshot(rc: RuleContext) -> dict:
    """Minimal inputs needed to reproduce a rule decision (FR-112 audit)."""
    return {
        "aqi_category": rc.aqi_category,
        "data_status": rc.data_status,
        "activities": sorted(rc.activities),
        "has_purifier": rc.has_purifier,
        "sensitivity": rc.sensitivity,
        "open_commute": rc.open_commute,
    }


def get_user_profile(db: Session, client_id: str | None) -> tuple[User | None, Profile | None]:
    """Load a client user and optional profile when an ID is supplied."""
    if not client_id:
        return None, None
    user = db.get(User, client_id)
    return user, (user.profile if user else None)


def rule_context(
    air: AirContext, profile: Profile | None, activities: set[str] | None = None
) -> RuleContext:
    """Translate air and profile state into deterministic rule inputs."""
    acts = set(activities or set())
    travel_mode = None
    if profile and profile.routine:
        routine = profile.routine
        travel_mode = routine.get("travel_mode")
        if routine.get("outdoor_activity"):
            acts.add("outdoor_exercise")
    if profile and profile.travel_mode:
        travel_mode = travel_mode or profile.travel_mode
    return RuleContext(
        aqi_category=air.category,
        data_status=air.status,
        activities=acts,
        has_purifier=bool(profile.purifier_flag) if profile else False,
        sensitivity=bool(profile and profile.sensitivity_flags),
        open_commute=travel_mode in OPEN_MODES,
    )
