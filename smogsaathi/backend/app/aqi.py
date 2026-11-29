"""CPCB national AQI: breakpoint interpolation, sub-index maximum (SRS 8.2).

Fallback only — used when an official AQI value is missing. Results computed
here must always be labelled "computed". Pure functions; no AI involved.
"""

from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal

CATEGORIES = ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"]

LABELS = {"pm25": "PM2.5", "pm10": "PM10", "no2": "NO2", "so2": "SO2", "co": "CO", "o3": "O3"}

# (conc_lo, conc_hi, index_lo, index_hi) per pollutant.
# Units: PM2.5/PM10/NO2/SO2/O3 in ug/m3, CO in mg/m3.
# Final bands are open-ended in the CPCB table; concentrations above the last
# listed breakpoint are clamped to the 401-500 band ceiling.
BREAKPOINTS: dict[str, list[tuple[float, float, int, int]]] = {
    "pm25": [
        (0, 30, 0, 50),
        (31, 60, 51, 100),
        (61, 90, 101, 200),
        (91, 120, 201, 300),
        (121, 250, 301, 400),
        (251, 500, 401, 500),
    ],
    "pm10": [
        (0, 50, 0, 50),
        (51, 100, 51, 100),
        (101, 250, 101, 200),
        (251, 350, 201, 300),
        (351, 430, 301, 400),
        (431, 1000, 401, 500),
    ],
    "no2": [
        (0, 40, 0, 50),
        (41, 80, 51, 100),
        (81, 180, 101, 200),
        (181, 280, 201, 300),
        (281, 400, 301, 400),
        (401, 1000, 401, 500),
    ],
    "so2": [
        (0, 40, 0, 50),
        (41, 80, 51, 100),
        (81, 380, 101, 200),
        (381, 800, 201, 300),
        (801, 1600, 301, 400),
        (1601, 2000, 401, 500),
    ],
    "co": [
        (0, 1.0, 0, 50),
        (1.1, 2.0, 51, 100),
        (2.1, 10, 101, 200),
        (10.1, 17, 201, 300),
        (17.1, 34, 301, 400),
        (34.1, 50, 401, 500),
    ],
    "o3": [
        (0, 50, 0, 50),
        (51, 100, 51, 100),
        (101, 168, 101, 200),
        (169, 208, 201, 300),
        (209, 748, 301, 400),
        (749, 1000, 401, 500),
    ],
}


def sub_index(pollutant: str, concentration: float) -> float | None:
    """Linear interpolation of one pollutant's sub-index.

    CPCB prescribes concentration rounding before breakpoint lookup: integer
    for PM2.5/PM10/NO2/SO2/O3, one decimal for CO. This also closes the
    integer-band gaps (e.g. PM2.5 = 30.5 would otherwise match no band).
    """
    bands = BREAKPOINTS.get(pollutant)
    if bands is None or concentration is None or concentration < 0:
        return None
    if concentration != concentration or concentration in (float("inf"), float("-inf")):
        return None  # NaN / infinity are not measurements
    if pollutant == "co":
        concentration = float(Decimal(str(concentration)).quantize(Decimal("0.1"), ROUND_HALF_UP))
    else:
        concentration = float(Decimal(str(concentration)).quantize(Decimal("1"), ROUND_HALF_UP))
    for c_lo, c_hi, i_lo, i_hi in bands:
        if c_lo <= concentration <= c_hi:
            if c_hi == c_lo:
                return float(i_lo)
            return (i_hi - i_lo) / (c_hi - c_lo) * (concentration - c_lo) + i_lo
    # Above the table: clamp to the top index (never extrapolate beyond 500).
    return float(bands[-1][3]) if concentration > bands[-1][1] else None


def category_for(aqi: float) -> str:
    """Map a rounded AQI to its CPCB category."""
    if aqi <= 50:
        return CATEGORIES[0]
    if aqi <= 100:
        return CATEGORIES[1]
    if aqi <= 200:
        return CATEGORIES[2]
    if aqi <= 300:
        return CATEGORIES[3]
    if aqi <= 400:
        return CATEGORIES[4]
    return CATEGORIES[5]


def compute_aqi(pollutants: Mapping[str, float | None]) -> dict | None:
    """Compute AQI as max sub-index. Returns None when no usable pollutant.

    Minimum-data rule (SRS 8.1): at least 3 pollutants including PM2.5 or PM10
    is enforced by the reliability layer; this function computes what it can.
    Only the dominant sub-index is rounded to the final integer AQI.
    """
    indices: dict[str, float] = {}
    for pollutant, concentration in pollutants.items():
        if concentration is None:
            continue
        index = sub_index(pollutant, concentration)
        if index is not None:
            indices[pollutant] = index
    if not indices:
        return None
    dominant = max(indices, key=lambda pollutant: indices[pollutant])
    aqi = round(indices[dominant])
    return {
        "aqi": aqi,
        "aqi_category": category_for(aqi),
        "dominant_pollutant": dominant,
        "aqi_origin": "computed",
    }
