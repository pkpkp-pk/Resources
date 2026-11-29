"""Deterministic guidance-rule engine (SRS 4.4, 8.3, 8.4).

Rules are data (append-only GuidanceRule rows). This module evaluates them
against a validated context and returns structured recommendations. No AI.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from .models import GuidanceRule

CPCB = "CPCB National Air Quality Index, category guidance (2014)"
NCDC = "MoHFW/NCDC advisory on air pollution and health (2025)"
EPA = "US EPA, Guide to Air Cleaners in the Home (2018)"

# Seed order = evaluation order; data notices come first.
SEED_RULES: list[dict] = [
    {
        "rule_id": "DATA_UNAVAILABLE",
        "aqi_categories": ["*"],
        "conditions": {"data_status": "Unavailable"},
        "action_code": "NO_NUMERIC_ADVICE",
        "text_key": "rec.data_unavailable",
        "source_citation": CPCB,
    },
    {
        "rule_id": "DATA_DELAYED",
        "aqi_categories": ["*"],
        "conditions": {"data_status": "Delayed"},
        "action_code": "WARN_STALE",
        "text_key": "rec.data_delayed",
        "source_citation": CPCB,
    },
    {
        "rule_id": "DATA_INCOMPLETE",
        "aqi_categories": ["*"],
        "conditions": {"data_status": "Incomplete"},
        "action_code": "WARN_PARTIAL",
        "text_key": "rec.data_incomplete",
        "source_citation": CPCB,
    },
    {
        "rule_id": "OUTDOOR_EXERCISE_VERY_POOR",
        "aqi_categories": ["Very Poor", "Severe"],
        "conditions": {"activity": "outdoor_exercise"},
        "action_code": "MOVE_INDOOR",
        "text_key": "rec.move_indoor",
        "source_citation": NCDC,
    },
    {
        "rule_id": "MASK_OUTDOORS_VERY_POOR",
        "aqi_categories": ["Very Poor", "Severe"],
        "conditions": {},
        "action_code": "WEAR_MASK",
        "text_key": "rec.mask_outdoors",
        "source_citation": NCDC,
    },
    {
        "rule_id": "COMMUTE_ENCLOSED_VERY_POOR",
        "aqi_categories": ["Very Poor", "Severe"],
        "conditions": {"open_commute": True},
        "action_code": "ENCLOSED_COMMUTE",
        "text_key": "rec.commute_enclosed",
        "source_citation": NCDC,
    },
    {
        "rule_id": "SENSITIVE_GROUP_POOR",
        "aqi_categories": ["Poor", "Very Poor", "Severe"],
        "conditions": {"sensitivity": True},
        "action_code": "PROTECT_SENSITIVE",
        "text_key": "rec.children_elderly",
        "source_citation": NCDC,
    },
    {
        "rule_id": "PURIFIER_ON_POOR",
        "aqi_categories": ["Poor", "Very Poor", "Severe"],
        "conditions": {"has_purifier": True},
        "action_code": "RUN_PURIFIER",
        "text_key": "rec.purifier_on",
        "source_citation": EPA,
    },
    {
        "rule_id": "WINDOWS_TIMING_POOR",
        "aqi_categories": ["Poor", "Very Poor", "Severe"],
        "conditions": {},
        "action_code": "VENTILATION_TIMING",
        "text_key": "rec.windows_timing",
        "source_citation": NCDC,
    },
    {
        "rule_id": "REDUCE_EXERTION_POOR",
        "aqi_categories": ["Poor"],
        "conditions": {},
        "action_code": "REDUCE_EXERTION",
        "text_key": "rec.reduce_exertion_poor",
        "source_citation": CPCB,
    },
    {
        "rule_id": "MODERATE_SENSITIVE",
        "aqi_categories": ["Moderate"],
        "conditions": {"sensitivity": True},
        "action_code": "REDUCE_EXERTION",
        "text_key": "rec.moderate_sensitive",
        "source_citation": CPCB,
    },
    {
        "rule_id": "ENJOY_OUTDOORS_GOOD",
        "aqi_categories": ["Good", "Satisfactory"],
        "conditions": {},
        "action_code": "ENJOY_OUTDOORS",
        "text_key": "rec.enjoy_outdoors",
        "source_citation": CPCB,
    },
]


def seed_rules(db: Session) -> None:
    """Insert version 1 of each seed rule if that rule_id has no rows yet."""
    for spec in SEED_RULES:
        exists = db.query(GuidanceRule).filter_by(rule_id=spec["rule_id"]).first()
        if not exists:
            db.add(
                GuidanceRule(
                    version=1,
                    effective_from=datetime(2026, 1, 1, tzinfo=UTC),
                    change_note="Initial reviewed rule set",
                    **spec,
                )
            )
    db.commit()


def active_rules(db: Session) -> list[GuidanceRule]:
    """Latest effective version per rule_id, in seed order then rule_id."""
    rules = db.query(GuidanceRule).filter(GuidanceRule.effective_from <= datetime.now(UTC)).all()
    latest: dict[str, GuidanceRule] = {}
    for rule in rules:
        current = latest.get(rule.rule_id)
        if current is None or rule.version > current.version:
            latest[rule.rule_id] = rule
    order = {spec["rule_id"]: i for i, spec in enumerate(SEED_RULES)}
    return sorted(latest.values(), key=lambda r: (order.get(r.rule_id, len(order)), r.rule_id))


@dataclass
class RuleContext:
    aqi_category: str | None
    data_status: str
    activities: set[str] = field(default_factory=set)
    has_purifier: bool = False
    sensitivity: bool = False
    open_commute: bool = False


def _conditions_match(conditions: dict, ctx: RuleContext) -> bool:
    """Match supported scalar predicates and activity set membership."""
    for key, expected in conditions.items():
        if key == "activity" and expected not in ctx.activities:
            return False
        if key == "has_purifier" and ctx.has_purifier != expected:
            return False
        if key == "sensitivity" and ctx.sensitivity != expected:
            return False
        if key == "open_commute" and ctx.open_commute != expected:
            return False
        if key == "data_status" and ctx.data_status != expected:
            return False
    return True


def evaluate(rules: list[GuidanceRule], ctx: RuleContext) -> list[GuidanceRule]:
    """Evaluate in input order; Unavailable returns only the no-numeric-advice rule."""
    if ctx.data_status == "Unavailable":
        return [r for r in rules if r.action_code == "NO_NUMERIC_ADVICE"]
    matched = []
    for rule in rules:
        if rule.conditions.get("data_status") and rule.conditions["data_status"] != ctx.data_status:
            continue
        if rule.aqi_categories != ["*"] and ctx.aqi_category not in rule.aqi_categories:
            continue
        if _conditions_match(rule.conditions, ctx):
            matched.append(rule)
    return matched
