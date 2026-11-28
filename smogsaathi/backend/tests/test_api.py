import uuid

import pytest

from app import ratelimit
from app.config import settings

ANAND_VIHAR = {"lat": 28.6469, "lon": 77.3160}
GURUGRAM = {"lat": 28.4300, "lon": 77.0650}
NOIDA = {"lat": 28.6280, "lon": 77.3650}


def test_healthz(client):
    assert client.get("/healthz").json() == {"ok": True}


def test_current_reliable_computed_aqi(client):
    data = client.get("/v1/air/current", params=ANAND_VIHAR).json()
    assert data["data_status"]["status"] == "Reliable"
    assert data["station"]["name"] == "Anand Vihar"
    assert data["station"]["distance_km"] == 0.0
    reading = data["reading"]
    assert reading["aqi"] == 345
    assert reading["aqi_category"] == "Very Poor"
    assert reading["aqi_origin"] == "computed"
    assert reading["dominant_pollutant"] == "pm25"
    assert reading["source"] == "fixture"
    assert data["weather"]["temp_c"] == 18.5
    assert "not_personal_exposure" in data["notices"]


def test_current_delayed_station(client):
    data = client.get("/v1/air/current", params=GURUGRAM).json()
    assert data["data_status"]["status"] == "Delayed"
    assert data["data_status"]["age_minutes"] >= 299
    assert data["reading"] is not None  # cached reading still shown with its age


def test_current_incomplete_station(client):
    data = client.get("/v1/air/current", params=NOIDA).json()
    assert data["data_status"]["status"] == "Incomplete"


def test_stations_list(client):
    data = client.get("/v1/air/stations", params={**ANAND_VIHAR, "radius": 50}).json()
    names = [s["name"] for s in data["stations"]]
    assert "Anand Vihar" in names
    assert data["stations"][0]["distance_km"] <= data["stations"][-1]["distance_km"]


def test_insights_today_rule_output_and_log(client):
    data = client.get("/v1/insights/today", params=ANAND_VIHAR).json()
    assert data["data_status"]["status"] == "Reliable"
    assert data["explanation_source"] == "template"  # no Gemini key in tests
    assert data["not_medical_advice"] is True
    rule_ids = [r["rule_id"] for r in data["recommendations"]]
    assert "MASK_OUTDOORS_VERY_POOR" in rule_ids
    for rec in data["recommendations"]:
        assert rec["source_citation"] and rec["version"] == 1
        assert rec["data_timestamp"]


def test_insights_hindi(client):
    data = client.get("/v1/insights/today", params={**ANAND_VIHAR, "lang": "hi"}).json()
    assert data["language"] == "hi"
    assert any("अ" <= ch <= "९" for ch in data["detected"])


def test_assistant_jogging_question(client):
    response = client.post("/v1/assistant/ask",
                           json={"question": "Is it safe to go jogging now?", **ANAND_VIHAR})
    data = response.json()
    assert response.status_code == 200
    assert "indoors" in data["answer"]
    assert any(s["rule_id"] == "OUTDOOR_EXERCISE_VERY_POOR" for s in data["sources"])
    assert data["as_of"]


def test_assistant_hinglish_jogging_question(client):
    response = client.post("/v1/assistant/ask",
                           json={"question": "Kal subah jogging karna safe rahega? दौड़ सुरक्षित है?",
                                 "language": "hi", **ANAND_VIHAR})
    data = response.json()
    assert response.status_code == 200
    assert any(s["rule_id"] == "OUTDOOR_EXERCISE_VERY_POOR" for s in data["sources"])
    assert any("अ" <= ch <= "९" for ch in data["answer"])


def test_assistant_medical_redirect(client):
    response = client.post("/v1/assistant/ask",
                           json={"question": "Which medication dosage should I take for asthma?",
                                 **ANAND_VIHAR})
    data = response.json()
    assert "cannot help with diagnosis" in data["answer"]
    assert data["sources"] == []


def test_assistant_delayed_data_disclosed_first(client):
    response = client.post("/v1/assistant/ask",
                           json={"question": "Should I open the windows?", **GURUGRAM})
    data = response.json()
    assert data["data_status"]["status"] == "Delayed"
    assert data["answer"].startswith("Note: the air-quality data is Delayed")


def test_profile_consent_required(client):
    cid = str(uuid.uuid4())
    response = client.put("/v1/profile", headers={"X-Client-Id": cid},
                          json={"language": "en", "consent_given": False})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "consent_required"


ROUTINE = {"wake_time": "06:30", "sleep_time": "23:00", "commute_start": "08:30",
           "commute_duration_minutes": 40, "travel_mode": "walk",
           "outdoor_activity": {"type": "run", "time": "07:00", "duration_minutes": 30}}


def test_profile_plan_export_delete_journey(client):
    cid = str(uuid.uuid4())
    headers = {"X-Client-Id": cid}
    body = {"language": "en", "consent_given": True, "routine": ROUTINE,
            "location": {**ANAND_VIHAR, "label": "Anand Vihar"}, "purifier_flag": True,
            "sensitivity_flags": ["children"]}
    saved = client.put("/v1/profile", headers=headers, json=body)
    assert saved.status_code == 200
    assert saved.json()["consent_at"]
    assert saved.json()["location"]["lat"] == 28.65  # coarsened

    fetched = client.get("/v1/profile", headers=headers).json()
    assert fetched["routine"]["travel_mode"] == "walk"

    plan = client.get("/v1/plan/today", headers=headers).json()
    assert plan["items"]
    run = next(i for i in plan["items"] if i["kind"] == "outdoor")
    assert run["conflict"] is True  # Very Poor fixture

    exported = client.get("/v1/me/export", headers=headers).json()
    assert exported["profile"]["routine"]["wake_time"] == "06:30"

    assert client.delete("/v1/me", headers=headers).json() == {"deleted": True}
    assert client.get("/v1/profile", headers=headers).status_code == 404


def test_plan_requires_routine(client):
    cid = str(uuid.uuid4())
    headers = {"X-Client-Id": cid}
    client.put("/v1/profile", headers=headers,
               json={"consent_given": True, "location": ANAND_VIHAR})
    response = client.get("/v1/plan/today", headers=headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "routine_required"


def test_admin_health_token(client):
    assert client.get("/v1/admin/health").status_code == 403
    data = client.get("/v1/admin/health", headers={"X-Admin-Token": "dev-admin"}).json()
    assert data["stations_total"] == 4
    assert data["status_counts"]["Reliable"] == 2
    assert data["status_counts"]["Delayed"] == 1
    assert data["status_counts"]["Incomplete"] == 1
    assert data["last_ingestion_at"]


def test_assistant_rate_limit(client, monkeypatch):
    ratelimit._hits.clear()
    monkeypatch.setattr(settings, "assistant_rate_limit_per_minute", 2)
    for _ in range(2):
        assert client.post("/v1/assistant/ask",
                           json={"question": "AQI?", **ANAND_VIHAR}).status_code == 200
    response = client.post("/v1/assistant/ask", json={"question": "AQI?", **ANAND_VIHAR})
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "rate_limited"
    ratelimit._hits.clear()


def test_question_length_cap(client):
    response = client.post("/v1/assistant/ask",
                           json={"question": "x" * 1001, **ANAND_VIHAR})
    assert response.status_code == 422
