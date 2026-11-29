// Routine defaults and the canonical profile PUT payload builder.

export const DEFAULT_ROUTINE = {
  wake_time: "06:30",
  sleep_time: "23:00",
  commute_start: "08:30",
  commute_duration_minutes: 40,
  travel_mode: "car",
  outdoor_activity: { type: "run", time: "07:00", duration_minutes: 30 },
  work_area: "",
};

export function profilePayload(value, location, fallbackLabel) {
  const routine = value.routine
    ? {
        ...value.routine,
        commute_duration_minutes: Number(
          value.routine.commute_duration_minutes,
        ),
        work_area: value.routine.work_area || "",
        outdoor_activity: value.routine.outdoor_activity
          ? {
              ...value.routine.outdoor_activity,
              duration_minutes: Number(
                value.routine.outdoor_activity.duration_minutes,
              ),
            }
          : null,
      }
    : null;

  return {
    language: value.language,
    consent_given: true,
    location: {
      lat: Number(location.lat),
      lon: Number(location.lon),
      label: location.label?.trim() || fallbackLabel,
    },
    routine,
    purifier_flag: Boolean(value.purifier_flag),
    sensitivity_flags: value.sensitivity_flags || [],
  };
}
