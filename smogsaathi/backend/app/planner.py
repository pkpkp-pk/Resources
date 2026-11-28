"""Hour-by-hour daily plan from routine + current validated context (FR-042/043/046).

P0 assumption: the current reading applies to all hours (no forecast source in
P0). The assumption is returned with every plan and shown in the UI.
"""
from datetime import datetime, timedelta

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


def build_plan(routine: dict, air: AirContext, lang: str = "en") -> dict:
    observed = iso(air.reading.observed_at) if air.reading else None
    items: list[dict] = []

    def add(start_min: int, end_min: int, label: str, kind: str) -> dict:
        item = {"start": _hhmm(start_min), "end": _hhmm(end_min), "label": label, "kind": kind,
                "aqi_band": air.category, "conflict": False, "alternative": None,
                "data_timestamp": observed}
        items.append(item)
        return item

    wake = _minutes(routine.get("wake_time", "06:30"))
    sleep = _minutes(routine.get("sleep_time", "23:00"))
    add(sleep, wake, "Sleep", "sleep")

    activity = routine.get("outdoor_activity")
    if activity:
        start = _minutes(activity.get("time", "07:00"))
        duration = int(activity.get("duration_minutes", 30))
        label = f"Outdoor {activity.get('type', 'activity')}"
        item = add(start, start + duration, label, "outdoor")
        if air.category in BAD_OUTDOOR and air.status != "Unavailable":
            item["conflict"] = True
            item["alternative"] = line("plan.alt_indoor", lang)

    commute_start = routine.get("commute_start")
    if commute_start:
        start = _minutes(commute_start)
        duration = int(routine.get("commute_duration_minutes", 40))
        mode = routine.get("travel_mode", "car")
        item = add(start, start + duration, f"Commute ({mode})", "commute")
        if mode in OPEN_MODES and air.category in BAD_COMMUTE and air.status != "Unavailable":
            item["conflict"] = True
            item["alternative"] = line("plan.alt_enclosed", lang)
        # Return leg, assumed 9 hours after the outbound trip.
        add(start + 9 * 60, start + 9 * 60 + duration, f"Return commute ({mode})", "commute")
        add(start + duration, start + 9 * 60, "Work / study", "routine")

    add(wake, wake + 30, "Morning routine", "routine")
    items.sort(key=lambda i: _minutes(i["start"]))
    return {"data_status": air.data_status(),
            "assumption": "current_reading_applied_all_hours",
            "assumption_text": line("plan.assumption", lang),
            "items": items}
