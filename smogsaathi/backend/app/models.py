from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    """Return the current timezone-aware UTC datetime for database defaults."""
    return datetime.now(UTC)


class Station(Base):
    __tablename__ = "station"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(256))
    city: Mapped[str] = mapped_column(String(128))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    readings: Mapped[list["Reading"]] = relationship(back_populates="station")


class Reading(Base):
    __tablename__ = "reading"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[str] = mapped_column(ForeignKey("station.id"), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    pm25: Mapped[float | None] = mapped_column(Float, nullable=True)
    pm10: Mapped[float | None] = mapped_column(Float, nullable=True)
    no2: Mapped[float | None] = mapped_column(Float, nullable=True)
    so2: Mapped[float | None] = mapped_column(Float, nullable=True)
    co: Mapped[float | None] = mapped_column(Float, nullable=True)
    o3: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi: Mapped[float | None] = mapped_column(Float, nullable=True)
    aqi_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    aqi_origin: Mapped[str] = mapped_column(String(16), default="official")  # official | computed
    dominant_pollutant: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source: Mapped[str] = mapped_column(String(32))
    raw_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # purged after 30 days
    station: Mapped[Station] = relationship(back_populates="readings")


class WeatherObs(Base):
    __tablename__ = "weather_obs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    area: Mapped[str] = mapped_column(String(128), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(32))


class GuidanceRule(Base):
    """Append-only, versioned rules (DR-005). Never update rows in place."""

    __tablename__ = "guidance_rule"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[int] = mapped_column(Integer)
    aqi_categories: Mapped[list] = mapped_column(JSON)  # e.g. ["Very Poor", "Severe"]
    conditions: Mapped[dict] = mapped_column(JSON, default=dict)
    action_code: Mapped[str] = mapped_column(String(64))
    text_key: Mapped[str] = mapped_column(String(64))
    source_citation: Mapped[str] = mapped_column(String(512))
    effective_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    change_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class User(Base):
    __tablename__ = "user"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # anonymous client UUID
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    profile: Mapped["Profile | None"] = relationship(back_populates="user", uselist=False)


class Profile(Base):
    __tablename__ = "profile"
    user_id: Mapped[str] = mapped_column(ForeignKey("user.id"), primary_key=True)
    routine: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    purifier_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    travel_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sensitivity_flags: Mapped[list] = mapped_column(JSON, default=list)
    # Coarse location only (DR-008): station id + rounded coordinates + label.
    location: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    user: Mapped[User] = relationship(back_populates="profile")


class IngestionRun(Base):
    __tablename__ = "ingestion_run"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provider: Mapped[str] = mapped_column(String(32))
    stations_ok: Mapped[int] = mapped_column(Integer, default=0)
    stations_failed: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class RecommendationLog(Base):
    __tablename__ = "recommendation_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(32), default="insights")  # insights | assistant | plan
    context_snapshot: Mapped[dict] = mapped_column(JSON)
    rule_ids: Mapped[list] = mapped_column(JSON)
    ai_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation_source: Mapped[str] = mapped_column(String(16), default="template")
    data_timestamps: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
