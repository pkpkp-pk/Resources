from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import api_error
from ..models import Profile, RecommendationLog, User

router = APIRouter(prefix="/v1", tags=["profile"])

TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


class OutdoorActivity(BaseModel):
    type: str = Field(default="run", max_length=32)
    time: str = Field(pattern=TIME)
    duration_minutes: int = Field(default=30, ge=5, le=300)


class Routine(BaseModel):
    wake_time: str = Field(pattern=TIME)
    sleep_time: str = Field(pattern=TIME)
    commute_start: str | None = Field(None, pattern=TIME)
    commute_duration_minutes: int = Field(default=40, ge=5, le=240)
    travel_mode: str = Field(default="car", pattern="^(car|bus|metro|two_wheeler|walk|cycle)$")
    outdoor_activity: OutdoorActivity | None = None
    work_area: str | None = Field(None, max_length=128)


class LocationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    label: str | None = Field(None, max_length=128)


class ProfileIn(BaseModel):
    language: str = Field(default="en", pattern="^(en|hi)$")
    consent_given: bool = False
    location: LocationIn | None = None
    routine: Routine | None = None
    purifier_flag: bool = False
    sensitivity_flags: list[str] = Field(default_factory=list)
    travel_mode: str | None = None


def profile_public(user: User, profile: Profile | None) -> dict:
    """Serialize a user and profile without internal database fields."""
    return {
        "language": user.language,
        "consent_at": user.consent_at.isoformat() if user.consent_at else None,
        "location": profile.location if profile else None,
        "routine": profile.routine if profile else None,
        "purifier_flag": profile.purifier_flag if profile else False,
        "sensitivity_flags": profile.sensitivity_flags if profile else [],
        "travel_mode": profile.travel_mode if profile else None,
    }


@router.get("/profile")
def get_profile(
    x_client_id: str | None = Header(None, alias="X-Client-Id"), db: Session = Depends(get_db)
) -> dict:
    """Return the stored client profile or raise profile_not_found."""
    user = db.get(User, x_client_id) if x_client_id else None
    if not user or not user.profile:
        raise api_error(404, "profile_not_found", "No profile for this client yet.")
    return profile_public(user, user.profile)


@router.put("/profile")
def put_profile(
    body: ProfileIn,
    x_client_id: str | None = Header(None, alias="X-Client-Id"),
    db: Session = Depends(get_db),
) -> dict:
    """Create or update consented profile, preferences, and coarse location."""
    if not x_client_id:
        raise api_error(400, "client_id_required", "Send the X-Client-Id header.")
    user = db.get(User, x_client_id)
    if not user:
        user = User(id=x_client_id)
        db.add(user)
    if not user.consent_at:
        if not body.consent_given:
            raise api_error(
                400, "consent_required", "Consent is required before storing profile data (FR-003)."
            )
        user.consent_at = datetime.now(UTC)
    user.language = body.language
    profile = user.profile
    if not profile:
        profile = Profile(user_id=user.id)
        db.add(profile)
    profile.routine = body.routine.model_dump() if body.routine else None
    profile.purifier_flag = body.purifier_flag
    profile.sensitivity_flags = [
        f for f in body.sensitivity_flags if f in {"children", "older_adults", "respiratory"}
    ]
    profile.travel_mode = body.travel_mode
    if body.location:
        # DR-008: coarse location only — round to 2 decimals (~1 km).
        profile.location = {
            "lat": round(body.location.lat, 2),
            "lon": round(body.location.lon, 2),
            "label": body.location.label,
        }
    db.commit()
    return profile_public(user, profile)


@router.get("/me/export")
def export_me(
    x_client_id: str | None = Header(None, alias="X-Client-Id"), db: Session = Depends(get_db)
) -> dict:
    """Export the client's profile and recommendation history as JSON-compatible data."""
    user = db.get(User, x_client_id) if x_client_id else None
    if not user:
        raise api_error(404, "profile_not_found", "No data for this client.")
    logs = db.query(RecommendationLog).filter_by(user_id=user.id).all()
    return {
        "user": {
            "id": user.id,
            "language": user.language,
            "created_at": user.created_at.isoformat(),
            "consent_at": user.consent_at.isoformat() if user.consent_at else None,
        },
        "profile": profile_public(user, user.profile),
        "recommendation_log": [
            {
                "kind": entry.kind,
                "context_snapshot": entry.context_snapshot,
                "rule_ids": entry.rule_ids,
                "text": entry.ai_text,
                "created_at": entry.created_at.isoformat(),
            }
            for entry in logs
        ],
    }


@router.delete("/me")
def delete_me(
    x_client_id: str | None = Header(None, alias="X-Client-Id"), db: Session = Depends(get_db)
) -> dict:
    """Delete the client's history, profile, and user record."""
    user = db.get(User, x_client_id) if x_client_id else None
    if not user:
        raise api_error(404, "profile_not_found", "No data for this client.")
    # DR-007: profile, routine and history removed immediately.
    db.query(RecommendationLog).filter_by(user_id=user.id).delete()
    if user.profile:
        db.delete(user.profile)
    db.delete(user)
    db.commit()
    return {"deleted": True}
