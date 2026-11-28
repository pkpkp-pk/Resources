"""Reading reliability and plausibility (SRS 4.3, 8.1).

Failing values are flagged and excluded, never corrected (FR-023).
Nothing here estimates or interpolates missing values (FR-026).
"""
from datetime import datetime, timedelta, timezone

import math

POLLUTANTS = ["pm25", "pm10", "no2", "so2", "co", "o3"]

# Physically implausible ceilings (ug/m3; CO mg/m3). Configurable per deployment.
CEILINGS = {"pm25": 1500.0, "pm10": 2000.0, "no2": 2000.0, "so2": 2500.0,
            "co": 100.0, "o3": 1200.0}
# Maximum allowed jump versus the previous reading of the same station.
RATE_LIMITS = {"pm25": 400.0, "pm10": 600.0, "no2": 500.0, "so2": 500.0,
               "co": 20.0, "o3": 500.0}

STATUSES = ["Unavailable", "Incomplete", "Delayed", "Reliable"]


def plausible_values(values: dict[str, float | None],
                     previous: dict[str, float | None] | None = None
                     ) -> tuple[dict[str, float], list[str]]:
    """Return (accepted values, flagged pollutant names)."""
    accepted: dict[str, float] = {}
    flagged: list[str] = []
    for p in POLLUTANTS:
        v = values.get(p)
        if v is None:
            continue
        if not math.isfinite(v):
            flagged.append(p)  # NaN/inf are not measurements
            continue
        bad = v < 0 or v > CEILINGS[p]
        if not bad and previous and previous.get(p) is not None:
            bad = abs(v - previous[p]) > RATE_LIMITS[p]
        if bad:
            flagged.append(p)
        else:
            accepted[p] = v
    return accepted, flagged


def reading_status(values: dict[str, float | None] | None,
                   observed_at: datetime | None,
                   now: datetime | None = None,
                   freshness_hours: float = 3.0) -> str:
    """First matching status, top to bottom (SRS 8.1)."""
    now = now or datetime.now(timezone.utc)
    if not values:
        return "Unavailable"
    present = [p for p in POLLUTANTS if values.get(p) is not None]
    if not present:
        return "Unavailable"
    if len(present) < 3 or (values.get("pm25") is None and values.get("pm10") is None):
        return "Incomplete"
    if observed_at is None:
        return "Unavailable"
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)
    if observed_at > now + timedelta(minutes=15):
        return "Unavailable"  # future timestamp beyond clock skew is implausible
    age_hours = (now - observed_at).total_seconds() / 3600
    if age_hours > freshness_hours:
        return "Delayed"
    return "Reliable"


def age_minutes(observed_at: datetime | None, now: datetime | None = None) -> int | None:
    if observed_at is None:
        return None
    now = now or datetime.now(timezone.utc)
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)
    return int((now - observed_at).total_seconds() // 60)
