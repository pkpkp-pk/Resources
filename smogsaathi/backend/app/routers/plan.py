from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from ..context import build_air_context, get_user_profile
from ..db import get_db
from ..errors import api_error
from ..planner import build_plan
from .insights import resolve_location

router = APIRouter(prefix="/v1/plan", tags=["plan"])


@router.get("/today")
def plan_today(lat: float | None = Query(None), lon: float | None = Query(None),
               lang: str | None = Query(None, pattern="^(en|hi)$"),
               x_client_id: str | None = Header(None, alias="X-Client-Id"),
               db: Session = Depends(get_db)):
    user, profile = get_user_profile(db, x_client_id)
    if not profile or not profile.routine:
        raise api_error(400, "routine_required",
                        "Save a routine in Settings before generating a plan (FR-040).")
    lat, lon = resolve_location(lat, lon, profile)
    language = lang or (user.language if user else "en")
    air = build_air_context(db, lat, lon)
    return build_plan(profile.routine, air, language)
