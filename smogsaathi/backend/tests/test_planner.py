from app.context import AirContext
from app.planner import build_plan

ROUTINE = {
    "wake_time": "06:30",
    "sleep_time": "23:00",
    "commute_start": "08:30",
    "commute_duration_minutes": 40,
    "travel_mode": "walk",
    "outdoor_activity": {"type": "run", "time": "07:00", "duration_minutes": 30},
}


def air(category):
    return AirContext(status="Reliable", category=category, aqi=350)


def test_outdoor_run_flagged_at_very_poor():
    plan = build_plan(ROUTINE, air("Very Poor"))
    run = next(i for i in plan["items"] if i["kind"] == "outdoor")
    assert run["conflict"] is True
    assert run["alternative"]


def test_outdoor_run_fine_at_good():
    plan = build_plan(ROUTINE, air("Good"))
    run = next(i for i in plan["items"] if i["kind"] == "outdoor")
    assert run["conflict"] is False


def test_open_commute_flagged_at_severe():
    plan = build_plan(ROUTINE, air("Severe"))
    commute = next(i for i in plan["items"] if i["kind"] == "commute")
    assert commute["conflict"] is True
    assert "enclosed" in commute["alternative"].lower()


def test_enclosed_commute_not_flagged():
    routine = {**ROUTINE, "travel_mode": "metro"}
    plan = build_plan(routine, air("Severe"))
    commute = next(i for i in plan["items"] if i["kind"] == "commute")
    assert commute["conflict"] is False


def test_items_sorted_and_assumption_stated():
    plan = build_plan(ROUTINE, air("Poor"))
    starts = [i["start"] for i in plan["items"]]
    assert starts == sorted(starts)
    assert plan["assumption"] == "current_reading_applied_all_hours"
