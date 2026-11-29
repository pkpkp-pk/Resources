from app.db import SessionLocal
from app.rules import RuleContext, active_rules, evaluate, seed_rules


def _rules():
    db = SessionLocal()
    seed_rules(db)
    rules = active_rules(db)
    db.close()
    return rules


RULES = _rules()


def codes(ctx):
    return [r.action_code for r in evaluate(RULES, ctx)]


def test_very_poor_outdoor_exercise_moves_indoor():
    ctx = RuleContext(
        aqi_category="Very Poor", data_status="Reliable", activities={"outdoor_exercise"}
    )
    assert "MOVE_INDOOR" in codes(ctx)
    assert "WEAR_MASK" in codes(ctx)


def test_no_exercise_rule_without_activity():
    ctx = RuleContext(aqi_category="Very Poor", data_status="Reliable")
    assert "MOVE_INDOOR" not in codes(ctx)


def test_unavailable_suppresses_numeric_advice():
    ctx = RuleContext(
        aqi_category=None,
        data_status="Unavailable",
        activities={"outdoor_exercise"},
        has_purifier=True,
    )
    assert codes(ctx) == ["NO_NUMERIC_ADVICE"]


def test_delayed_adds_warning():
    ctx = RuleContext(aqi_category="Poor", data_status="Delayed")
    assert "WARN_STALE" in codes(ctx)


def test_good_day():
    ctx = RuleContext(aqi_category="Good", data_status="Reliable")
    assert codes(ctx) == ["ENJOY_OUTDOORS"]


def test_purifier_rule_requires_purifier():
    base = {"aqi_category": "Poor", "data_status": "Reliable"}
    assert "RUN_PURIFIER" in codes(RuleContext(has_purifier=True, **base))
    assert "RUN_PURIFIER" not in codes(RuleContext(has_purifier=False, **base))


def test_open_commute_only_for_open_modes():
    base = {"aqi_category": "Severe", "data_status": "Reliable"}
    assert "ENCLOSED_COMMUTE" in codes(RuleContext(open_commute=True, **base))
    assert "ENCLOSED_COMMUTE" not in codes(RuleContext(open_commute=False, **base))


def test_sensitive_moderate():
    ctx = RuleContext(aqi_category="Moderate", data_status="Reliable", sensitivity=True)
    assert codes(ctx) == ["REDUCE_EXERTION"]


def test_every_rule_has_citation_and_version():
    for rule in RULES:
        assert rule.source_citation
        assert rule.version >= 1
        assert rule.effective_from is not None
