from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from ..aqi import LABELS
from ..context import (build_air_context, get_user_profile, iso, rule_context,
                       rule_context_snapshot)
from ..db import get_db
from ..errors import api_error, recommendations_payload
from ..gemini import explain
from ..models import RecommendationLog
from ..rules import active_rules, evaluate
from ..text import line

router = APIRouter(prefix="/v1/insights", tags=["insights"])
IST = ZoneInfo("Asia/Kolkata")


def resolve_location(lat, lon, profile):
    if lat is not None and lon is not None:
        return lat, lon
    if profile and profile.location:
        return profile.location["lat"], profile.location["lon"]
    raise api_error(400, "location_required",
                    "Provide lat/lon or save a location in your profile.")


def ist_time(dt: datetime | None) -> str:
    if dt is None:
        return "unknown"
    if dt.tzinfo is None:
        from datetime import timezone
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(IST).strftime("%H:%M IST")


@router.get("/today")
def today(lat: float | None = Query(None), lon: float | None = Query(None),
          lang: str | None = Query(None, pattern="^(en|hi)$"),
          x_client_id: str | None = Header(None, alias="X-Client-Id"),
          db: Session = Depends(get_db)):
    user, profile = get_user_profile(db, x_client_id)
    lat, lon = resolve_location(lat, lon, profile)
    language = lang or (user.language if user else "en")
    air = build_air_context(db, lat, lon)
    rc = rule_context(air, profile)
    matched = evaluate(active_rules(db), rc)
    observed = iso(air.reading.observed_at) if air.reading else None
    recommendations = recommendations_payload(matched, language, observed, air=air)

    if air.status == "Unavailable":
        detected = line("detected.unavailable", language)
    else:
        detected = line("detected.summary", language,
                        station=air.station.name, aqi=air.aqi, category=air.category,
                        pollutant=LABELS.get(air.dominant, "n/a"), time=ist_time(air.reading.observed_at))
    template = " ".join([detected] + [r["detail"] for r in recommendations[:3]])
    payload = {"context": air.snapshot(), "recommendations": recommendations,
               "rule_ids": [r.rule_id for r in matched], "template_text": template}
    explanation, source, _ = explain(payload, question=None, language=language)

    db.add(RecommendationLog(
        user_id=x_client_id, kind="insights",
        context_snapshot={**air.snapshot(), "rule_inputs": rule_context_snapshot(rc)},
        rule_ids=[f"{r.rule_id}@v{r.version}" for r in matched], ai_text=explanation,
        explanation_source=source,
        data_timestamps={"reading": observed,
                         "weather": iso(air.weather.observed_at) if air.weather else None}))
    db.commit()

    return {"data_status": air.data_status(),
            "context": {"station_name": air.station.name if air.station else None,
                        "aqi": air.aqi, "aqi_category": air.category, "observed_at": observed,
                        "source": air.reading.source if air.reading else None},
            "detected": detected, "explanation": explanation,
            "recommendations": recommendations, "explanation_source": source,
            "language": language, "not_medical_advice": True}
