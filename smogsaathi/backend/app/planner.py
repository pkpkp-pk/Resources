"""Hour-by-hour daily plan from routine + current validated context (FR-042/043/046).

P0 assumption: the current reading applies to all hours (no forecast source in
P0). The assumption is returned with every plan and shown in the UI.

Conflicts come from the versioned rule engine when `matched` rules are passed
in (production path); each flagged item carries the rule ID and version.
"""
from .context import AirContext, iso
from .text import line

BAD_OUTDOOR = {"Poor", "Very Poor", "Severe"}
BAD_COMMUTE = {"Very Poor", "Severe"}
OPEN_MODES = {"walk", "cycle", "two_wheeler"}


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _hhmm(minutes: int) -> str:
    minutes %= 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def build_plan(routine: dict, air: AirContext, lang: str = "en", matched=None) -> dict:
    observed = iso(air.reading.observed_at) if air.reading else None
    items: list[dict] = []
    busy: list[tuple[int, int]] = []  # non-sleep event intervals for gap filling

    # Rule-engine verdicts (production) or category fallback (isolated use).
    move_indoor = next((r for r in matched or []
                        if r.action_code in {"MOVE_INDOOR", "REDUCE_EXERTION"}), None)
    enclosed = next((r for r in matched or [] if r.action_code == "ENCLOSED_COMMUTE"), None)

    def add(start_min: int, end_min: int, label: str, kind: str) -> dict:
        item = {"start": _hhmm(start_min), "end": _hhmm(end_min), "label": label, "kind": kind,
                "aqi_band": air.category, "conflict": False, "alternative": None,
                "rule_id": None, "rule_version": None, "data_timestamp": observed}
        items.append(item)
        if kind != "sleep":
            busy.append((start_min, end_min))
        return item

    def flag(item: dict, rule, alternative_key: str) -> None:
        item["conflict"] = True
        item["alternative"] = line(alternative_key, lang)
        if rule is not None:
            item["rule_id"] = rule.rule_id
            item["rule_version"] = rule.version

    wake = _minutes(routine.get("wake_time", "06:30"))
    sleep = _minutes(routine.get("sleep_time", "23:00"))
    add(sleep, wake, line("plan.sleep", lang), "sleep")

    activity = routine.get("outdoor_activity")
    if activity:
        start = _minutes(activity.get("time", "07:00"))
        duration = int(activity.get("duration_minutes", 30))
        label = line("plan.outdoor", lang, type=activity.get("type", "activity"))
        item = add(start, start + duration, label, "outdoor")
        conflict = (move_indoor is not None) if matched is not None else air.category in BAD_OUTDOOR
        if conflict and air.status != "Unavailable":
            flag(item, move_indoor, "plan.alt_indoor")

    commute_start = routine.get("commute_start")
    if commute_start:
        start = _minutes(commute_start)
        duration = int(routine.get("commute_duration_minutes", 40))
        mode = routine.get("travel_mode", "car")
        conflict = ((enclosed is not None) if matched is not None
                    else (mode in OPEN_MODES and air.category in BAD_COMMUTE))
        for leg_start, key in ((start, "plan.commute"), (start + 9 * 60, "plan.return_commute")):
            item = add(leg_start, leg_start + duration, line(key, lang, mode=mode), "commute")
            # Both legs face the same conditions; the return leg is evaluated too.
            if conflict and air.status != "Unavailable":
                flag(item, enclosed, "plan.alt_enclosed")
        add(start + duration, start + 9 * 60, line("plan.work", lang), "routine")

    add(wake, wake + 30, line("plan.morning", lang), "routine")

    # FR-042: fill the remaining waking hours so the plan covers the whole day.
    day_end = sleep if sleep > wake else sleep + 1440
    for hour in range(wake, day_end, 60):
        if not any(start < hour + 60 and hour < end for start, end in busy):
            add(hour, hour + 60, line("plan.free", lang), "free")

    items.sort(key=lambda i: _minutes(i["start"]))
    return {"data_status": air.data_status(),
            "assumption": "current_reading_applied_all_hours",
            "assumption_text": line("plan.assumption", lang),
            "items": items}
