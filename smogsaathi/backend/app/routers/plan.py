from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from ..context import build_air_context, get_user_profile, rule_context, rule_context_snapshot
from ..db import get_db
from ..errors import api_error
from ..models import RecommendationLog
from ..planner import build_plan
from ..rules import active_rules, evaluate
from .insights import resolve_location

router = APIRouter(prefix="/v1/plan", tags=["plan"])


@router.get("/today")
def plan_today(
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    lang: str | None = Query(None, pattern="^(en|hi)$"),
    x_client_id: str | None = Header(None, alias="X-Client-Id"),
    db: Session = Depends(get_db),
) -> dict:
    """Generate and audit today's rule-aware plan for a saved routine."""
    user, profile = get_user_profile(db, x_client_id)
    if not profile or not profile.routine:
        raise api_error(
            400, "routine_required", "Save a routine in Settings before generating a plan (FR-040)."
        )
    lat, lon = resolve_location(lat, lon, profile)
    language = lang or (user.language if user else "en")
    air = build_air_context(db, lat, lon)
    rc = rule_context(air, profile)
    matched = evaluate(active_rules(db), rc)
    plan = build_plan(profile.routine, air, language, matched=matched)

    # FR-112: planner decisions are audited like every other recommendation.
    db.add(
        RecommendationLog(
            user_id=x_client_id,
            kind="plan",
            context_snapshot={**air.snapshot(), "rule_inputs": rule_context_snapshot(rc)},
            rule_ids=[f"{r.rule_id}@v{r.version}" for r in matched],
            ai_text=None,
            explanation_source="rules",
            data_timestamps={"reading": plan["data_status"]["as_of"]},
        )
    )
    db.commit()
    return plan
