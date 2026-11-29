"""Hour-by-hour daily plan from routine + current validated context (FR-042/043/046).

P0 assumption: the current reading applies to all hours (no forecast source in
P0). The assumption is returned with every plan and shown in the UI.

Conflicts come from the versioned rule engine when `matched` rules are passed
in (production path); each flagged item carries the rule ID and version.

The timeline uses absolute minutes, so overnight routines (sleep past
midnight, late commutes) order correctly and free-time gaps never overlap
events or sleep. Items display HH:MM in 24-hour wrap; ordering uses the
absolute timeline.
"""

from dataclasses import dataclass, field

from .context import AirContext, iso
from .models import GuidanceRule
from .text import activity_label, line, mode_label

BAD_OUTDOOR = {"Poor", "Very Poor", "Severe"}
BAD_COMMUTE = {"Very Poor", "Severe"}
OPEN_MODES = {"walk", "cycle", "two_wheeler"}
MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 24 * MINUTES_PER_HOUR
HOURLY_SLOT_MINUTES = MINUTES_PER_HOUR
RETURN_COMMUTE_OFFSET_MINUTES = 9 * MINUTES_PER_HOUR
MORNING_ROUTINE_MINUTES = 30


def _minutes(hhmm: str) -> int:
    """Convert an HH:MM clock value to minutes after midnight."""
    h, m = hhmm.split(":")
    return int(h) * MINUTES_PER_HOUR + int(m)


def _hhmm(minutes: int) -> str:
    """Convert absolute minutes to HH:MM, wrapping at midnight."""
    minutes %= MINUTES_PER_DAY
    return f"{minutes // MINUTES_PER_HOUR:02d}:{minutes % MINUTES_PER_HOUR:02d}"


@dataclass
class _PlanState:
    air: AirContext
    lang: str
    observed: str | None
    items: list[dict] = field(default_factory=list)
    busy: list[tuple[int, int]] = field(default_factory=list)  # non-sleep intervals


def _select_conflict_rules(
    matched: list[GuidanceRule] | None,
) -> tuple[GuidanceRule | None, GuidanceRule | None]:
    """Pick the exercise and commute rules whose verdicts drive conflicts."""
    move_indoor = next(
        (r for r in matched or [] if r.action_code in {"MOVE_INDOOR", "REDUCE_EXERTION"}), None
    )
    enclosed = next((r for r in matched or [] if r.action_code == "ENCLOSED_COMMUTE"), None)
    return move_indoor, enclosed


def _add_item(state: _PlanState, start_min: int, end_min: int, label: str, kind: str) -> dict:
    """Append a schedule item; non-sleep intervals feed gap filling."""
    item = {
        "_abs": start_min,
        "start": _hhmm(start_min),
        "end": _hhmm(end_min),
        "label": label,
        "kind": kind,
        "aqi_band": state.air.category,
        "conflict": False,
        "alternative": None,
        "rule_id": None,
        "rule_version": None,
        "data_timestamp": state.observed,
    }
    state.items.append(item)
    if kind != "sleep":
        state.busy.append((start_min, end_min))
    return item


def _flag_item(
    state: _PlanState, item: dict, rule: GuidanceRule | None, alternative_key: str
) -> None:
    """Mark an item conflicted with localized alternative and rule metadata."""
    item["conflict"] = True
    item["alternative"] = line(alternative_key, state.lang)
    if rule is not None:
        item["rule_id"] = rule.rule_id
        item["rule_version"] = rule.version


def _add_outdoor_activity(
    state: _PlanState, routine: dict, move_indoor: GuidanceRule | None, rules_supplied: bool
) -> None:
    """Add the routine's outdoor activity; flag it when rules say to move it."""
    activity = routine.get("outdoor_activity")
    if not activity:
        return
    start = _minutes(activity.get("time", "07:00"))
    duration = int(activity.get("duration_minutes", 30))
    label = line(
        "plan.outdoor", state.lang, type=activity_label(activity.get("type", "other"), state.lang)
    )
    item = _add_item(state, start, start + duration, label, "outdoor")
    conflict = (move_indoor is not None) if rules_supplied else state.air.category in BAD_OUTDOOR
    if conflict and state.air.status != "Unavailable":
        _flag_item(state, item, move_indoor, "plan.alt_indoor")


def _add_commute_and_work(
    state: _PlanState, routine: dict, enclosed: GuidanceRule | None, rules_supplied: bool
) -> None:
    """Add both commute legs (same verdict) and the work block between them."""
    commute_start = routine.get("commute_start")
    if not commute_start:
        return
    start = _minutes(commute_start)
    duration = int(routine.get("commute_duration_minutes", 40))
    mode = routine.get("travel_mode", "car")
    conflict = (
        (enclosed is not None)
        if rules_supplied
        else (mode in OPEN_MODES and state.air.category in BAD_COMMUTE)
    )
    return_start = start + RETURN_COMMUTE_OFFSET_MINUTES
    for leg_start, key in ((start, "plan.commute"), (return_start, "plan.return_commute")):
        item = _add_item(
            state,
            leg_start,
            leg_start + duration,
            line(key, state.lang, mode=mode_label(mode, state.lang)),
            "commute",
        )
        if conflict and state.air.status != "Unavailable":
            _flag_item(state, item, enclosed, "plan.alt_enclosed")
    _add_item(state, start + duration, return_start, line("plan.work", state.lang), "routine")


def _fill_free_hours(state: _PlanState, wake: int, sleep: int) -> None:
    """Fill every waking gap with hourly free slots (FR-042).

    Gap complement, not a fixed grid: non-hour-aligned routines keep exact
    boundaries, and no slot overlaps an event or crosses into sleep.
    """
    day_end = sleep if sleep > wake else sleep + MINUTES_PER_DAY
    clipped = sorted(
        (max(start, wake), min(end, day_end))
        for start, end in state.busy
        if start < day_end and end > wake
    )
    cursor = wake
    gaps: list[tuple[int, int]] = []
    for start, end in clipped:
        if start > cursor:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < day_end:
        gaps.append((cursor, day_end))
    for gap_start, gap_end in gaps:
        for slot in range(gap_start, gap_end, HOURLY_SLOT_MINUTES):
            _add_item(
                state,
                slot,
                min(slot + HOURLY_SLOT_MINUTES, gap_end),
                line("plan.free", state.lang),
                "free",
            )


def build_plan(
    routine: dict,
    air: AirContext,
    lang: str = "en",
    matched: list[GuidanceRule] | None = None,
) -> dict:
    """Build a full-day schedule and flag rule conflicts without forecasting."""
    state = _PlanState(
        air=air, lang=lang, observed=iso(air.reading.observed_at) if air.reading else None
    )
    move_indoor, enclosed = _select_conflict_rules(matched)
    rules_supplied = matched is not None

    wake = _minutes(routine.get("wake_time", "06:30"))
    sleep = _minutes(routine.get("sleep_time", "23:00"))
    # Sleep tonight when bedtime is after wake; otherwise last night into today.
    sleep_end = wake + MINUTES_PER_DAY if sleep > wake else wake
    _add_item(state, sleep, sleep_end, line("plan.sleep", lang), "sleep")

    _add_outdoor_activity(state, routine, move_indoor, rules_supplied)
    _add_commute_and_work(state, routine, enclosed, rules_supplied)
    _add_item(state, wake, wake + MORNING_ROUTINE_MINUTES, line("plan.morning", lang), "routine")
    _fill_free_hours(state, wake, sleep)

    state.items.sort(key=lambda i: i["_abs"])
    for item in state.items:
        del item["_abs"]
    return {
        "data_status": air.data_status(),
        "assumption": "current_reading_applied_all_hours",
        "assumption_text": line("plan.assumption", lang),
        "items": state.items,
    }
