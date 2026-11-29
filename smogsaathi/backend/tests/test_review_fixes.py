"""Regression tests for code-review findings (Critical + Important + Minor)."""

from datetime import UTC, datetime, timedelta

import pytest

from app import ratelimit
from app.aqi import compute_aqi, sub_index
from app.config import settings
from app.context import AirContext, build_air_context
from app.corpus import retrieve
from app.db import SessionLocal
from app.gemini import (
    claims_allowed,
    explain,
    is_medical_question,
    numbers_grounded,
    stations_grounded,
)
from app.models import Reading, RecommendationLog, Station
from app.planner import build_plan
from app.rules import RuleContext, active_rules, evaluate
from app.text import t

PAYLOAD = {
    "context": {"aqi": 345, "station_name": "Anand Vihar"},
    "question": "is AQI 900 safe?",
    "rule_ids": ["MASK_OUTDOORS_VERY_POOR"],
    "template_text": "AQI 345. Wear a mask.",
}


# --- Critical 1: output validation ---


def test_wrong_station_name_rejected():
    assert not stations_grounded("Station R K Puram reports bad air.", PAYLOAD)
    assert stations_grounded("Station Anand Vihar reports bad air.", PAYLOAD)
    assert stations_grounded("The station is polluted.", PAYLOAD)


def test_medical_and_forecast_claims_rejected():
    assert not claims_allowed("You have asthma; take two puffs.")
    assert not claims_allowed("The forecast shows AQI will be 200 tomorrow.")
    assert claims_allowed("Wear a well-fitting N95 mask outdoors.")


def test_user_question_numbers_do_not_ground_answer():
    assert not numbers_grounded("AQI 900 is safe.", PAYLOAD)  # 900 only in question
    assert numbers_grounded("AQI 345 is very poor.", PAYLOAD)


def test_cited_rule_ids_null_is_safe(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"explanation": "AQI 345. Wear a mask.", "cited_rule_ids": null}'
                                }
                            ]
                        }
                    }
                ]
            }

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", lambda *a, **kw: FakeResponse())
    text, source, cited = explain(PAYLOAD, question=None, language="en")
    assert source == "gemini" and cited == []


# --- Important 1: medical detection ---


@pytest.mark.parametrize(
    "q",
    [
        "Can you diagnose me?",
        "What is the diagnosis?",
        "Please prescribe something",
        "Which medicine should I take?",
        "Is two puffs of inhaler safe?",
    ],
)
def test_medical_variants_detected(q):
    assert is_medical_question(q)


def test_medical_emergency_needs_no_location(client):
    response = client.post(
        "/v1/assistant/ask", json={"question": "Emergency: severe chest pain, what medicine?"}
    )
    assert response.status_code == 200
    assert "cannot help with diagnosis" in response.json()["answer"]


# --- Important 2: fractional AQI ---


def test_fractional_concentration_rounded_per_cpcb():
    assert sub_index("pm25", 30.5) == 51  # rounds to 31, second band floor
    assert sub_index("pm25", 30.4) == 50  # rounds to 30
    result = compute_aqi({"pm25": 30.5, "pm10": 40.0, "no2": 20.0})
    assert result["aqi"] == 51 and result["dominant_pollutant"] == "pm25"


# --- Important 3: Incomplete gets no computed AQI ---


def test_incomplete_station_has_no_computed_aqi():
    db = SessionLocal()
    try:
        db.add(
            Station(
                id="partial-station",
                name="Partial",
                city="Delhi",
                lat=28.61,
                lon=77.21,
                source="openaq",
            )
        )
        db.add(
            Reading(
                station_id="partial-station",
                observed_at=datetime.now(UTC),
                pm25=100.0,
                source="openaq",
            )
        )
        db.commit()
        ctx = build_air_context(db, station_id="partial-station")
        assert ctx.status == "Incomplete"
        assert ctx.aqi is None and ctx.category is None
    finally:
        db.close()


# --- Important 4: per-sensor timestamps ---


def test_mixed_observation_times_not_mislabelled(monkeypatch):
    from app.ingestion import OpenAQProvider

    now = datetime.now(UTC)
    old = (now - timedelta(hours=5)).isoformat()
    provider = OpenAQProvider()
    monkeypatch.setattr(
        provider,
        "_get",
        lambda path, **params: {
            "results": [
                {"sensorsId": 11, "value": 120.0, "datetime": {"utc": now.isoformat()}},
                {"sensorsId": 12, "value": 999.0, "datetime": {"utc": old}},
            ]
        },
    )
    monkeypatch.setattr(provider, "_sync_weather", lambda db, station: None)
    location = {
        "id": 3000,
        "name": "Mixed",
        "_city": "Delhi",
        "coordinates": {"latitude": 28.6, "longitude": 77.2},
        "sensors": [
            {"id": 11, "parameter": {"name": "pm25", "units": "µg/m³"}},
            {"id": 12, "parameter": {"name": "pm10", "units": "µg/m³"}},
        ],
    }
    db = SessionLocal()
    try:
        assert provider._sync_location(db, location) is True
        db.commit()
        reading = db.query(Reading).filter_by(station_id="openaq-3000").one()
        assert reading.pm25 == 120.0
        assert reading.pm10 is None  # 5-hour-old PM10 excluded, not re-dated
    finally:
        db.close()


# --- Important 5: nearest usable station ---


def test_implausible_closest_station_does_not_hide_usable_one():
    db = SessionLocal()
    try:
        # Unique area far from fixture stations: no cross-test interference.
        db.add(
            Station(
                id="bad-close", name="Bad", city="Delhi", lat=27.0100, lon=77.0100, source="openaq"
            )
        )
        db.add(
            Station(
                id="good-far", name="Good", city="Delhi", lat=27.0200, lon=77.0200, source="openaq"
            )
        )
        now = datetime.now(UTC)
        db.add(
            Reading(
                station_id="bad-close",
                observed_at=now,
                pm25=-5.0,
                pm10=-1.0,
                no2=-2.0,
                source="openaq",
            )
        )
        db.add(
            Reading(
                station_id="good-far",
                observed_at=now,
                pm25=100.0,
                pm10=180.0,
                no2=40.0,
                source="openaq",
            )
        )
        db.commit()
        ctx = build_air_context(db, lat=27.01, lon=77.01)
        assert ctx.station.id == "good-far"
        assert ctx.status == "Reliable"
    finally:
        db.close()


# --- Important 6: curated retrieval ---


def test_retrieval_returns_cited_passages():
    passages = retrieve("Is it safe to go jogging now?")
    assert any(p["passage_id"] == "NCDC2025-EXERCISE" for p in passages)
    assert all(p["citation"] for p in passages)
    assert retrieve("Should I open the windows?")[0]["passage_id"] == "NCDC2025-VENTILATION"
    assert retrieve("xyzzy") == []


def test_assistant_response_includes_passages(client):
    response = client.post(
        "/v1/assistant/ask",
        json={"question": "Is it safe to go jogging now?", "lat": 28.6469, "lon": 77.3160},
    )
    data = response.json()
    assert any(p["passage_id"] == "NCDC2025-EXERCISE" for p in data["passages"])


# --- Important 7/8: planner ---

ROUTINE = {
    "wake_time": "06:30",
    "sleep_time": "23:00",
    "commute_start": "08:30",
    "commute_duration_minutes": 40,
    "travel_mode": "walk",
    "outdoor_activity": {"type": "run", "time": "07:00", "duration_minutes": 30},
}


def test_plan_covers_waking_day_hourly():
    plan = build_plan(ROUTINE, AirContext(status="Reliable", category="Good"))
    kinds = {i["kind"] for i in plan["items"]}
    assert "free" in kinds  # gaps filled, not just two events
    assert len(plan["items"]) >= 10


def test_return_commute_also_flagged_with_rule_metadata():
    db = SessionLocal()
    try:
        rules = active_rules(db)
        air = AirContext(status="Reliable", category="Severe", aqi=450)
        matched = evaluate(
            rules,
            RuleContext(
                aqi_category="Severe",
                data_status="Reliable",
                open_commute=True,
                activities={"outdoor_exercise"},
            ),
        )
        plan = build_plan(ROUTINE, air, matched=matched)
        legs = [i for i in plan["items"] if i["kind"] == "commute"]
        assert len(legs) == 2
        for leg in legs:
            assert leg["conflict"] is True
            assert leg["rule_id"] == "COMMUTE_ENCLOSED_VERY_POOR"
            assert leg["rule_version"] == 1
    finally:
        db.close()


def test_plan_decision_logged(client):
    import uuid

    cid = str(uuid.uuid4())
    client.put(
        "/v1/profile",
        headers={"X-Client-Id": cid},
        json={
            "consent_given": True,
            "routine": ROUTINE,
            "location": {"lat": 28.6469, "lon": 77.3160},
        },
    )
    client.get("/v1/plan/today", headers={"X-Client-Id": cid})
    db = SessionLocal()
    try:
        log = db.query(RecommendationLog).filter_by(user_id=cid, kind="plan").one()
        assert log.rule_ids
        assert "rule_inputs" in log.context_snapshot
    finally:
        db.close()


# --- Important 9: traceability fields ---


def test_recommendations_have_reason_code_and_source(client):
    data = client.get("/v1/insights/today", params={"lat": 28.6469, "lon": 77.3160}).json()
    for rec in data["recommendations"]:
        assert rec["reason_code"]
        assert rec["data_source"] == "fixture"


# --- Important 11: rate limiting ---


def test_forwarded_for_and_user_buckets(client, monkeypatch):
    ratelimit._hits.clear()
    monkeypatch.setattr(settings, "assistant_rate_limit_per_minute", 1)
    body = {"question": "AQI?", "lat": 28.6469, "lon": 77.3160}
    assert (
        client.post(
            "/v1/assistant/ask", json=body, headers={"X-Forwarded-For": "1.1.1.1"}
        ).status_code
        == 200
    )
    # Different real client behind same proxy IP gets its own bucket.
    assert (
        client.post(
            "/v1/assistant/ask", json=body, headers={"X-Forwarded-For": "2.2.2.2"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/assistant/ask", json=body, headers={"X-Forwarded-For": "1.1.1.1"}
        ).status_code
        == 429
    )
    ratelimit._hits.clear()


# --- Important 15: Hindi ventilation wording ---


def test_hindi_ventilation_condition_not_reversed():
    assert t("rec.windows_timing", "hi")["detail"].startswith("जब तक बाहरी हवा खराब है")


# --- Minor 4: NaN / future timestamps ---


def test_nan_and_future_rejected():
    from app.reliability import plausible_values, reading_status

    accepted, flagged = plausible_values({"pm25": float("nan")})
    assert flagged == ["pm25"] and accepted == {}
    now = datetime.now(UTC)
    future = now + timedelta(hours=2)
    values = {"pm25": 100.0, "pm10": 180.0, "no2": 40.0}
    assert reading_status(values, future, now) == "Unavailable"
