"""Reading reliability and plausibility (SRS 4.3, 8.1).

Failing values are flagged and excluded, never corrected (FR-023).
Nothing here estimates or interpolates missing values (FR-026).
"""

import math
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

POLLUTANTS = ["pm25", "pm10", "no2", "so2", "co", "o3"]

# Physically implausible ceilings (ug/m3; CO mg/m3). Configurable per deployment.
CEILINGS = {"pm25": 1500.0, "pm10": 2000.0, "no2": 2000.0, "so2": 2500.0, "co": 100.0, "o3": 1200.0}
# Maximum allowed jump versus the previous reading of the same station.
RATE_LIMITS = {"pm25": 400.0, "pm10": 600.0, "no2": 500.0, "so2": 500.0, "co": 20.0, "o3": 500.0}

STATUSES = ["Unavailable", "Incomplete", "Delayed", "Reliable"]
MAX_CLOCK_SKEW = timedelta(minutes=15)
SECONDS_PER_HOUR = 3600
SECONDS_PER_MINUTE = 60


def plausible_values(
    values: dict[str, float | None], previous: dict[str, float | None] | None = None
) -> tuple[dict[str, float], list[str]]:
    """Exclude non-finite, out-of-range, or implausibly fast-changing values.

    Return (accepted values, flagged pollutant names); flagged measurements are
    never corrected or substituted with the previous reading.
    """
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
        previous_value = previous.get(p) if previous else None
        if not bad and previous_value is not None:
            bad = abs(v - previous_value) > RATE_LIMITS[p]
        if bad:
            flagged.append(p)
        else:
            accepted[p] = v
    return accepted, flagged


def reading_status(
    values: Mapping[str, float | None] | None,
    observed_at: datetime | None,
    now: datetime | None = None,
    freshness_hours: float = 3.0,
) -> str:
    """Apply Unavailable/Incomplete/Delayed/Reliable rules in priority order.

    Incomplete requires fewer than three pollutants or neither particulate
    measurement; timestamps beyond a small clock-skew allowance are unusable.
    """
    now = now or datetime.now(UTC)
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
        observed_at = observed_at.replace(tzinfo=UTC)
    if observed_at > now + MAX_CLOCK_SKEW:
        return "Unavailable"  # future timestamp beyond clock skew is implausible
    age_hours = (now - observed_at).total_seconds() / SECONDS_PER_HOUR
    if age_hours > freshness_hours:
        return "Delayed"
    return "Reliable"


def age_minutes(observed_at: datetime | None, now: datetime | None = None) -> int | None:
    """Return whole minutes since observation, treating naive datetimes as UTC."""
    if observed_at is None:
        return None
    now = now or datetime.now(UTC)
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=UTC)
    return int((now - observed_at).total_seconds() // SECONDS_PER_MINUTE)
