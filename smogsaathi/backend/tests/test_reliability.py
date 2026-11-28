from datetime import datetime, timedelta, timezone

from app.reliability import plausible_values, reading_status

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
FULL = {"pm25": 100.0, "pm10": 180.0, "no2": 40.0, "so2": 10.0, "co": 1.0, "o3": 30.0}


def test_unavailable_when_no_values():
    assert reading_status(None, NOW, NOW) == "Unavailable"
    assert reading_status({}, NOW, NOW) == "Unavailable"
    assert reading_status({p: None for p in FULL}, NOW, NOW) == "Unavailable"


def test_incomplete_when_too_few_pollutants():
    assert reading_status({"pm25": 100.0, "pm10": 180.0}, NOW, NOW) == "Incomplete"


def test_incomplete_without_any_pm():
    values = {"no2": 40.0, "so2": 10.0, "o3": 30.0}
    assert reading_status(values, NOW, NOW) == "Incomplete"


def test_delayed_when_older_than_threshold():
    old = NOW - timedelta(hours=3, minutes=1)
    assert reading_status(FULL, old, NOW) == "Delayed"
    fresh = NOW - timedelta(hours=2, minutes=59)
    assert reading_status(FULL, fresh, NOW) == "Reliable"


def test_configurable_threshold():
    old = NOW - timedelta(hours=2)
    assert reading_status(FULL, old, NOW, freshness_hours=1.0) == "Delayed"


def test_reliable():
    assert reading_status(FULL, NOW - timedelta(minutes=30), NOW) == "Reliable"


def test_plausibility_negative_and_ceiling():
    accepted, flagged = plausible_values({"pm25": -1.0, "pm10": 5000.0, "no2": 40.0})
    assert flagged == ["pm25", "pm10"]
    assert accepted == {"no2": 40.0}


def test_plausibility_jump_rate_limit():
    accepted, flagged = plausible_values({"pm25": 900.0}, previous={"pm25": 100.0})
    assert flagged == ["pm25"] and accepted == {}
    accepted, flagged = plausible_values({"pm25": 150.0}, previous={"pm25": 100.0})
    assert flagged == [] and accepted == {"pm25": 150.0}


def test_flagged_values_excluded_never_corrected():
    accepted, flagged = plausible_values({"pm25": -50.0, "pm10": 100.0})
    assert "pm25" not in accepted  # not replaced with 0 or previous value


def test_all_flagged_means_unavailable():
    bad = {"pm25": -1.0, "pm10": -2.0, "no2": -3.0}
    accepted, _ = plausible_values(bad)
    assert reading_status(accepted, NOW, NOW) == "Unavailable"
