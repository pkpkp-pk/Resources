"""Regression tests for the adversarially verified quality-sweep findings."""

import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app import geocode, ingestion, ratelimit
from app.config import settings
from app.context import AirContext
from app.db import SessionLocal
from app.gemini import explain
from app.ingestion import OpenAQProvider, _retry, ingest_once
from app.models import Reading, RecommendationLog, Station
from app.planner import build_plan

ANAND_VIHAR = {"lat": 28.6469, "lon": 77.3160}
GURUGRAM = {"lat": 28.4300, "lon": 77.0650}
NOIDA = {"lat": 28.6280, "lon": 77.3650}
FULL = {"pm25": 100.0, "pm10": 180.0, "no2": 40.0, "so2": 10.0, "co": 1.0, "o3": 30.0}


# --- Shared evaluator parity (current vs stations vs admin) ---


def test_stations_incomplete_matches_current(client):
    current = client.get("/v1/air/current", params=NOIDA).json()
    stations = client.get("/v1/air/stations", params={**NOIDA, "radius": 50}).json()
    noida = next(s for s in stations["stations"] if s["id"] == "fixture-sector-62-noida")
    assert current["data_status"]["status"] == "Incomplete"
    assert noida["latest"]["status"] == "Incomplete"
    assert noida["latest"]["aqi"] is None  # no computed AQI on Incomplete anywhere


def test_stations_ancient_reading_unavailable(client):
    db = SessionLocal()
    try:
        db.add(
            Station(
                id="ancient-parity",
                name="Ancient",
                city="Delhi",
                lat=28.63,
                lon=77.22,
                source="openaq",
            )
        )
        db.add(
            Reading(
                station_id="ancient-parity",
                observed_at=datetime.now(UTC) - timedelta(days=30),
                source="openaq",
                **FULL,
            )
        )
        db.commit()
        stations = client.get("/v1/air/stations", params={**ANAND_VIHAR, "radius": 50}).json()
        row = next(s for s in stations["stations"] if s["id"] == "ancient-parity")
        assert row["latest"] is None  # not Delayed-with-AQI
    finally:
        db.close()


def test_admin_health_matches_current_on_implausible(client):
    db = SessionLocal()
    try:
        db.add(
            Station(
                id="negative-parity",
                name="Negative",
                city="Delhi",
                lat=28.63,
                lon=77.22,
                source="openaq",
            )
        )
        db.add(
            Reading(
                station_id="negative-parity",
                observed_at=datetime.now(UTC),
                pm25=-5.0,
                pm10=-1.0,
                no2=-2.0,
                source="openaq",
            )
        )
        db.commit()
        current = client.get(
            "/v1/air/current", params={**ANAND_VIHAR, "station_id": "negative-parity"}
        ).json()
        assert current["data_status"]["status"] == "Unavailable"
        health = client.get("/v1/admin/health", headers={"X-Admin-Token": "dev-admin"}).json()
        assert health["status_counts"]["Unavailable"] >= 1
    finally:
        db.close()


# --- Coordinate validation ---


@pytest.mark.parametrize(
    "params",
    [
        {"lat": 91, "lon": 77.0},
        {"lat": -91, "lon": 77.0},
        {"lat": 28.6, "lon": 181},
        {"lat": "inf", "lon": 77.0},
        {"lat": "nan", "lon": 77.0},
    ],
)
def test_insights_rejects_bad_coordinates(client, params):
    assert client.get("/v1/insights/today", params=params).status_code == 422


def test_plan_rejects_bad_coordinates(client):
    cid = str(uuid.uuid4())
    client.put(
        "/v1/profile",
        headers={"X-Client-Id": cid},
        json={
            "consent_given": True,
            "location": ANAND_VIHAR,
            "routine": {"wake_time": "06:30", "sleep_time": "23:00"},
        },
    )
    assert (
        client.get(
            "/v1/plan/today", params={"lat": "inf", "lon": 77.0}, headers={"X-Client-Id": cid}
        ).status_code
        == 422
    )


# --- Cron failure signalling ---


def test_cron_reports_ingestion_failure(client, monkeypatch):
    class BrokenProvider:
        def sync(self, db):
            raise httpx.ConnectError("upstream down")

    monkeypatch.setitem(ingestion.PROVIDERS, "fixture", BrokenProvider)
    response = client.get("/v1/admin/cron/ingest", headers={"X-Admin-Token": "dev-admin"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "ingestion_failed"


def test_cron_success_still_200(client):
    response = client.get("/v1/admin/cron/ingest", headers={"X-Admin-Token": "dev-admin"})
    assert response.status_code == 200 and response.json()["ingested"] is True


# --- Malformed upstream JSON ---


@pytest.mark.parametrize(
    "root",
    [
        [],
        {"candidates": None},
        {"candidates": []},
        {"candidates": [[]]},
        {"candidates": [{"content": None}]},
        {"candidates": [{"content": {"parts": None}}]},
    ],
)
def test_gemini_malformed_http200_falls_back(client, monkeypatch, root):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return root

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", lambda *a, **kw: FakeResponse())
    payload = {"context": {"aqi": 345}, "rule_ids": [], "template_text": "Template."}
    text, source, cited = explain(payload, question=None, language="en")
    assert (text, source, cited) == ("Template.", "template", [])


def test_geocode_malformed_http200(client, monkeypatch):
    def fake_get(url, **kwargs):
        # Both upstreams return the wrong shape (a valid empty Nominatim list
        # would be a legitimate 404, not an upstream failure).
        payload = [] if "open-meteo" in url else {}
        return httpx.Response(200, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(geocode.httpx, "get", fake_get)
    response = client.get("/v1/geo/resolve", params={"q": "Delhi"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "geocode_unavailable"
    assert response.json()["error"]["retry_hint"] == "Retry in a minute."


# --- Insights disclosure + no None placeholders ---


def test_insights_gemini_output_gets_status_disclosure(client, monkeypatch):
    monkeypatch.setattr(
        "app.routers.insights.explain",
        lambda payload, question, language: ("Wear a mask.", "gemini", []),
    )
    data = client.get("/v1/insights/today", params=GURUGRAM).json()  # Delayed fixture
    assert data["data_status"]["status"] == "Delayed"
    assert data["explanation"].startswith("Note: the air-quality data is Delayed")


def test_incomplete_summary_has_no_none_placeholders(client):
    data = client.get("/v1/insights/today", params=NOIDA).json()
    assert "None" not in data["detected"]
    assert "partial data" in data["detected"]
    response = client.post("/v1/assistant/ask", json={"question": "windows?", **NOIDA})
    assert "None" not in response.json()["answer"]


# --- Idempotent ingestion ---


def test_repeated_identical_poll_stays_one_row(monkeypatch):
    provider = OpenAQProvider()
    now = datetime.now(UTC).isoformat()
    monkeypatch.setattr(
        provider,
        "_get",
        lambda path, **params: {
            "results": [{"sensorsId": 11, "value": 120.0, "datetime": {"utc": now}}]
        },
    )
    monkeypatch.setattr(provider, "_sync_weather", lambda db, station: None)
    location = {
        "id": 4000,
        "name": "Idempotent",
        "_city": "Delhi",
        "coordinates": {"latitude": 28.6, "longitude": 77.2},
        "sensors": [{"id": 11, "parameter": {"name": "pm25", "units": "µg/m³"}}],
    }
    db = SessionLocal()
    try:
        assert provider._sync_location(db, location) is True
        db.commit()
        assert provider._sync_location(db, location) is True
        db.commit()
        assert db.query(Reading).filter_by(station_id="openaq-4000").count() == 1
    finally:
        db.close()


# --- Retry + retention independent of provider success ---


def test_retry_backoff_then_success(monkeypatch):
    calls = []
    sleeps = []
    monkeypatch.setattr("app.ingestion.time.sleep", sleeps.append)

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise httpx.ConnectError("down")
        return "ok"

    assert _retry(flaky) == "ok"
    assert len(calls) == 3 and sleeps == [1.0, 2.0]


def test_retry_exhaustion_reraises(monkeypatch):
    monkeypatch.setattr("app.ingestion.time.sleep", lambda s: None)
    with pytest.raises(httpx.ConnectError):
        _retry(lambda: (_ for _ in ()).throw(httpx.ConnectError("down")))


def test_retention_runs_despite_provider_failure(monkeypatch):
    db = SessionLocal()
    try:
        old_log = RecommendationLog(
            user_id="old",
            kind="assistant",
            context_snapshot={},
            rule_ids=[],
            data_timestamps={},
            created_at=datetime.now(UTC) - timedelta(days=91),
        )
        new_log = RecommendationLog(
            user_id="new",
            kind="assistant",
            context_snapshot={},
            rule_ids=[],
            data_timestamps={},
            created_at=datetime.now(UTC) - timedelta(days=89),
        )
        db.add_all([old_log, new_log])
        db.commit()
        old_id, new_id = old_log.id, new_log.id
    finally:
        db.close()

    class BrokenProvider:
        def sync(self, db):
            raise httpx.ConnectError("down")

    monkeypatch.setitem(ingestion.PROVIDERS, "fixture", BrokenProvider)
    assert ingest_once() is False

    db = SessionLocal()
    try:
        assert db.get(RecommendationLog, old_id) is None  # 91-day log purged anyway
        assert db.get(RecommendationLog, new_id) is not None
        run = (
            db.query(ingestion.IngestionRun)
            .order_by(ingestion.IngestionRun.started_at.desc())
            .first()
        )
        assert run.error and run.finished_at is not None
    finally:
        db.close()


# --- Planner overnight + continuous coverage ---


def _abs(hhmm, day=0):
    h, m = hhmm.split(":")
    return day * 1440 + int(h) * 60 + int(m)


def test_overnight_commute_ordering_and_sleep_overlap():
    routine = {
        "wake_time": "06:30",
        "sleep_time": "00:30",
        "commute_start": "23:00",
        "commute_duration_minutes": 40,
        "travel_mode": "car",
    }
    plan = build_plan(routine, AirContext(status="Reliable", category="Good"))
    items = plan["items"]
    labels = [i["label"] for i in items]
    outbound = next(i for i in items if i["label"].startswith("Commute"))
    returned = next(i for i in items if i["label"].startswith("Return commute"))
    work = next(i for i in items if i["label"] == "Work / study")
    sleep = next(i for i in items if i["kind"] == "sleep")
    assert outbound["start"] == "23:00" and outbound["end"] == "23:40"
    assert work["start"] == "23:40" and work["end"] == "08:00"
    assert returned["start"] == "08:00" and returned["end"] == "08:40"
    assert labels.index("Commute (car)") < labels.index("Return commute (car)")
    # Work (tonight 23:40 -> 08:00) must not overlap sleep (00:30 -> 06:30 today).
    sleep_interval = (_abs(sleep["start"]), _abs(sleep["end"]))
    work_interval = (_abs(work["start"]), _abs(work["end"], day=1))
    assert work_interval[0] >= sleep_interval[1]


def test_continuous_day_coverage_no_commute():
    routine = {"wake_time": "06:30", "sleep_time": "23:00"}
    plan = build_plan(routine, AirContext(status="Reliable", category="Good"))
    # Non-sleep items tile wake..sleep exactly, with no overlaps or gaps.
    intervals = sorted(
        (_abs(i["start"]), _abs(i["end"])) for i in plan["items"] if i["kind"] != "sleep"
    )
    cursor = _abs("06:30")
    for start, end in intervals:
        assert start == cursor, f"gap or overlap at {start} != {cursor}"
        cursor = end
    assert cursor == _abs("23:00")


def test_overnight_wake_coverage():
    routine = {"wake_time": "22:00", "sleep_time": "06:00"}
    plan = build_plan(routine, AirContext(status="Reliable", category="Good"))

    def absolute(item):
        # Slots after midnight belong to the next day on both boundaries.
        day = 1 if item["start"] < routine["wake_time"] else 0
        start = _abs(item["start"], day=day)
        end = _abs(item["end"], day=day + (1 if item["end"] < item["start"] else 0))
        return start, end

    intervals = sorted(absolute(i) for i in plan["items"] if i["kind"] != "sleep")
    cursor = _abs("22:00")
    for start, end in intervals:
        assert start == cursor
        cursor = end
    assert cursor == _abs("06:00", day=1)


# --- Rate limit: user bucket + window expiry ---


def test_user_bucket_survives_ip_change(client, monkeypatch):
    ratelimit._hits.clear()
    monkeypatch.setattr(settings, "assistant_rate_limit_per_minute", 1)
    body = {"question": "AQI?", **ANAND_VIHAR}
    assert (
        client.post(
            "/v1/assistant/ask",
            json=body,
            headers={"X-Forwarded-For": "1.1.1.1", "X-Client-Id": "user-a"},
        ).status_code
        == 200
    )
    # Same user, new IP: user bucket still blocks.
    assert (
        client.post(
            "/v1/assistant/ask",
            json=body,
            headers={"X-Forwarded-For": "2.2.2.2", "X-Client-Id": "user-a"},
        ).status_code
        == 429
    )
    # Different user, new IP: allowed.
    assert (
        client.post(
            "/v1/assistant/ask",
            json=body,
            headers={"X-Forwarded-For": "3.3.3.3", "X-Client-Id": "user-b"},
        ).status_code
        == 200
    )
    ratelimit._hits.clear()


def test_rate_limit_window_expires(client, monkeypatch):
    ratelimit._hits.clear()
    monkeypatch.setattr(settings, "assistant_rate_limit_per_minute", 1)
    clock = {"t": 1000.0}
    monkeypatch.setattr("app.ratelimit.time.monotonic", lambda: clock["t"])
    body = {"question": "AQI?", **ANAND_VIHAR}
    assert client.post("/v1/assistant/ask", json=body).status_code == 200
    assert client.post("/v1/assistant/ask", json=body).status_code == 429
    clock["t"] += 61  # past the 60-second window
    assert client.post("/v1/assistant/ask", json=body).status_code == 200
    ratelimit._hits.clear()


# --- Profile validation 422s ---


@pytest.mark.parametrize(
    "routine",
    [
        {"sleep_time": "23:00"},  # missing wake_time
        {"wake_time": "06:30"},  # missing sleep_time
        {"wake_time": "24:00", "sleep_time": "23:00"},  # invalid hour
        {"wake_time": "06:30", "sleep_time": "23:00", "commute_duration_minutes": 4},
        {"wake_time": "06:30", "sleep_time": "23:00", "commute_duration_minutes": 241},
        {"wake_time": "06:30", "sleep_time": "23:00", "travel_mode": "rocket"},
        {
            "wake_time": "06:30",
            "sleep_time": "23:00",
            "outdoor_activity": {"type": "run", "duration_minutes": 30},
        },  # missing time
        {
            "wake_time": "06:30",
            "sleep_time": "23:00",
            "outdoor_activity": {"type": "run", "time": "07:00", "duration_minutes": 301},
        },
    ],
)
def test_profile_routine_validation_422(client, routine):
    response = client.put(
        "/v1/profile",
        headers={"X-Client-Id": str(uuid.uuid4())},
        json={"consent_given": True, "routine": routine},
    )
    assert response.status_code == 422


def test_profile_location_bounds_422(client):
    response = client.put(
        "/v1/profile",
        headers={"X-Client-Id": str(uuid.uuid4())},
        json={"consent_given": True, "location": {"lat": 91, "lon": 77.0}},
    )
    assert response.status_code == 422


# --- Gemini failure paths through explain ---


@pytest.mark.parametrize("failure", ["connect", "http500", "invalid_json", "empty_text"])
def test_gemini_failure_paths_fall_back(monkeypatch, failure):
    class FakeResponse:
        def raise_for_status(self):
            if failure == "http500":
                raise httpx.HTTPStatusError(
                    "500", request=httpx.Request("POST", "https://x"), response=httpx.Response(500)
                )

        def json(self):
            if failure == "invalid_json":
                return {"candidates": [{"content": {"parts": [{"text": "not json"}]}}]}
            return {"candidates": [{"content": {"parts": [{"text": "  "}]}}]}

    def fake_post(*args, **kwargs):
        if failure == "connect":
            raise httpx.ConnectError("down")
        return FakeResponse()

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", fake_post)
    payload = {"context": {"aqi": 345}, "rule_ids": [], "template_text": "Template."}
    assert explain(payload, question=None, language="en") == ("Template.", "template", [])


def test_gemini_contradictory_precaution_falls_back(monkeypatch):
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
                                    "text": '{"explanation": "It is safe to exercise outdoors without a mask.",'
                                    ' "cited_rule_ids": []}'
                                }
                            ]
                        }
                    }
                ]
            }

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", lambda *a, **kw: FakeResponse())
    payload = {
        "context": {"aqi": 345},
        "recommendations": [{"action_code": "MOVE_INDOOR"}, {"action_code": "WEAR_MASK"}],
        "rule_ids": [],
        "template_text": "Move indoors.",
    }
    assert explain(payload, question=None, language="en") == ("Move indoors.", "template", [])


def test_gemini_negated_safety_warning_allowed(monkeypatch):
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
                                    "text": '{"explanation": "It is not safe to exercise outdoors.",'
                                    ' "cited_rule_ids": []}'
                                }
                            ]
                        }
                    }
                ]
            }

    monkeypatch.setattr("app.gemini.settings.gemini_api_key", "k")
    monkeypatch.setattr("app.gemini.httpx.post", lambda *a, **kw: FakeResponse())
    payload = {
        "context": {"aqi": 345},
        "recommendations": [{"action_code": "MOVE_INDOOR"}],
        "rule_ids": [],
        "template_text": "Move indoors.",
    }
    text, source, _ = explain(payload, question=None, language="en")
    assert source == "gemini"


# --- Worker wiring ---


def test_worker_main_wiring(monkeypatch):
    from app import worker

    created = []
    started = []
    sleeps = []
    monkeypatch.setattr(worker.Base.metadata, "create_all", created.append)
    monkeypatch.setattr(worker, "start_scheduler", lambda: started.append(1))

    def stop_after_one(seconds):
        sleeps.append(seconds)
        raise KeyboardInterrupt

    monkeypatch.setattr(worker.time, "sleep", stop_after_one)
    with pytest.raises(KeyboardInterrupt):
        worker.main()
    assert created == [worker.engine]
    assert started == [1]
    assert sleeps == [worker.WORKER_IDLE_SLEEP_SECONDS]
