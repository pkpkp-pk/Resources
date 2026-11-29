"""Area name / PIN code geocoding (FR-002).

External calls live only in the backend data layer (SRS 6). Open-Meteo's free
geocoder handles place names; Nominatim handles Indian 6-digit PIN codes and
acts as fallback. No API keys required.
"""

import re

import httpx

PIN = re.compile(r"^\d{6}$")
USER_AGENT = "SmogSaathi/1.0 (student air-quality project)"
GEOCODER_TIMEOUT_SECONDS = 10.0


class GeocodeError(Exception):
    """Upstream geocoder failed; distinct from 'no results'."""


def _open_meteo(query: str) -> dict | None:
    """Resolve a place name with Open-Meteo, returning coordinates and a label."""
    response = httpx.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": query, "count": 1, "language": "en", "format": "json"},
        timeout=GEOCODER_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("unexpected Open-Meteo geocode response shape")
    results = payload.get("results") or []
    if not isinstance(results, list):
        raise ValueError("Open-Meteo geocode results not a list")
    if not results:
        return None
    hit = results[0]
    if not isinstance(hit, dict):
        raise ValueError("malformed Open-Meteo geocode result")
    label = ", ".join(
        str(p) for p in [hit.get("name"), hit.get("admin1"), hit.get("country_code")] if p
    )
    return {"lat": hit["latitude"], "lon": hit["longitude"], "label": label}


def _nominatim(query: str) -> dict | None:
    """Resolve a place name or PIN with Nominatim, returning coordinates and a label."""
    params: dict[str, str | int] = {"q": query, "format": "json", "limit": 1}
    if PIN.match(query):
        params["countrycodes"] = "in"
    response = httpx.get(
        "https://nominatim.openstreetmap.org/search",
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=GEOCODER_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    results = response.json()
    if not isinstance(results, list):
        raise ValueError("unexpected Nominatim response shape")
    if not results:
        return None
    hit = results[0]
    if not isinstance(hit, dict):
        raise ValueError("malformed Nominatim result")
    return {
        "lat": float(hit["lat"]),
        "lon": float(hit["lon"]),
        "label": hit.get("display_name", query),
    }


def resolve_area(query: str) -> dict | None:
    """Return {lat, lon, label} or None when nothing matches.

    PIN codes use Nominatim only; other names try Open-Meteo, then Nominatim.
    Raises GeocodeError when every upstream fails (as opposed to answering
    with an empty result list).
    """
    query = query.strip()[:160]
    if not query:
        return None
    providers = [_nominatim] if PIN.match(query) else [_open_meteo, _nominatim]
    errors = []
    answered_empty = False
    for provider in providers:
        try:
            result = provider(query)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            errors.append(exc)
            continue
        if result:
            return result
        answered_empty = True
    if errors and not answered_empty:
        raise GeocodeError(str(errors[-1]))
    return None
