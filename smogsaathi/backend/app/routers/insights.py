from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from ..aqi import LABELS
from ..context import (
    AirContext,
    build_air_context,
    get_user_profile,
    iso,
    rule_context,
    rule_context_snapshot,
)
from ..db import get_db
from ..errors import api_error, ensure_status_disclosure, recommendations_payload
from ..gemini import explain
from ..models import Profile, RecommendationLog
from ..rules import active_rules, evaluate
from ..text import line

router = APIRouter(prefix="/v1/insights", tags=["insights"])
IST = ZoneInfo("Asia/Kolkata")


def resolve_location(
    lat: float | None, lon: float | None, profile: Profile | None
) -> tuple[float, float]:
    """Use explicit coordinates or the saved profile location, else raise location_required."""
    if lat is not None and lon is not None:
        return lat, lon
    if profile and profile.location:
        return profile.location["lat"], profile.location["lon"]
    raise api_error(400, "location_required", "Provide lat/lon or save a location in your profile.")


def ist_time(dt: datetime | None) -> str:
    """Format an observation datetime as an HH:MM IST string."""
    if dt is None:
        return "unknown"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(IST).strftime("%H:%M IST")


def detected_summary(air: AirContext, language: str) -> str:
    """Summarize what was detected, without None placeholders on partial data."""
    if air.status == "Unavailable":
        return line("detected.unavailable", language)
    if air.station is None or air.reading is None:
        return line("detected.unavailable", language)
    if air.aqi is None or air.category is None:
        # Incomplete data has no AQI; never render "AQI None (None)".
        return line(
            "detected.incomplete",
            language,
            station=air.station.name,
            time=ist_time(air.reading.observed_at),
        )
    return line(
        "detected.summary",
        language,
        station=air.station.name,
        aqi=air.aqi,
        category=air.category,
        pollutant=LABELS.get(air.dominant or "", "n/a"),
        time=ist_time(air.reading.observed_at),
    )


@router.get("/today")
def today(
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    lang: str | None = Query(None, pattern="^(en|hi)$"),
    x_client_id: str | None = Header(None, alias="X-Client-Id"),
    db: Session = Depends(get_db),
) -> dict:
    """Return localized daily insights, recommendations, and traceability metadata."""
    user, profile = get_user_profile(db, x_client_id)
    lat, lon = resolve_location(lat, lon, profile)
    language = lang or (user.language if user else "en")
    air = build_air_context(db, lat, lon)
    rc = rule_context(air, profile)
    matched = evaluate(active_rules(db), rc)
    observed = iso(air.reading.observed_at) if air.reading else None
    recommendations = recommendations_payload(matched, language, observed, air=air)

    detected = detected_summary(air, language)
    template = " ".join([detected] + [r["detail"] for r in recommendations[:3]])
    payload = {
        "context": air.snapshot(),
        "recommendations": recommendations,
        "rule_ids": [r.rule_id for r in matched],
        "template_text": template,
    }
    explanation, source, _ = explain(payload, question=None, language=language)
    # FR-035 holds on this path too, not only in the assistant.
    explanation = ensure_status_disclosure(explanation, air, language)

    db.add(
        RecommendationLog(
            user_id=x_client_id,
            kind="insights",
            context_snapshot={**air.snapshot(), "rule_inputs": rule_context_snapshot(rc)},
            rule_ids=[f"{r.rule_id}@v{r.version}" for r in matched],
            ai_text=explanation,
            explanation_source=source,
            data_timestamps={
                "reading": observed,
                "weather": iso(air.weather.observed_at) if air.weather else None,
            },
        )
    )
    db.commit()

    return {
        "data_status": air.data_status(),
        "context": {
            "station_name": air.station.name if air.station else None,
            "aqi": air.aqi,
            "aqi_category": air.category,
            "observed_at": observed,
            "source": air.reading.source if air.reading else None,
        },
        "detected": detected,
        "explanation": explanation,
        "recommendations": recommendations,
        "explanation_source": source,
        "language": language,
        "not_medical_advice": True,
    }
