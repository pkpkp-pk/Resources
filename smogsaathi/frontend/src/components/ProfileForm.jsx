import PropTypes from "prop-types";
import { useLanguage } from "../i18n.js";
import { DEFAULT_ROUTINE } from "../profile-utils.js";

const MODES = ["car", "bus", "metro", "two_wheeler", "walk", "cycle"];
const ACTIVITIES = ["run", "walk", "cycle", "other"];
const SENSITIVITIES = ["children", "older_adults", "respiratory"];

export default function ProfileForm({
  value,
  onChange,
  idPrefix = "profile",
  onLanguageChange,
}) {
  const { t } = useLanguage();
  const routine = value.routine;
  const routineEnabled = routine !== null && routine !== undefined;
  const outdoorEnabled = Boolean(routine?.outdoor_activity);

  const update = (field, next) => onChange({ ...value, [field]: next });
  const updateRoutine = (field, next) =>
    update("routine", { ...DEFAULT_ROUTINE, ...routine, [field]: next });
  const updateOutdoor = (field, next) =>
    updateRoutine("outdoor_activity", {
      type: "run",
      time: "07:00",
      duration_minutes: 30,
      ...routine?.outdoor_activity,
      [field]: next,
    });

  const toggleSensitivity = (flag) => {
    const current = value.sensitivity_flags || [];
    update(
      "sensitivity_flags",
      current.includes(flag)
        ? current.filter((item) => item !== flag)
        : [...current, flag],
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <label className="field-label" htmlFor={`${idPrefix}-language`}>
          {t("profile.languageLabel")}
        </label>
        <select
          id={`${idPrefix}-language`}
          className="field-input"
          value={value.language}
          onChange={(event) => {
            update("language", event.target.value);
            onLanguageChange?.(event.target.value);
          }}
        >
          <option value="en">{t("common.english")}</option>
          <option value="hi">{t("common.hindi")}</option>
        </select>
      </div>

      <section
        className="rounded-xl border border-slate-200 p-4"
        aria-labelledby={`${idPrefix}-routine-heading`}
      >
        <h3
          id={`${idPrefix}-routine-heading`}
          className="font-bold text-brand-900"
        >
          {t("profile.routineTitle")}
        </h3>
        <p className="mt-1 text-sm leading-6 text-slate-600">
          {t("profile.routineDescription")}
        </p>
        <label className="mt-4 flex min-h-11 cursor-pointer items-center gap-3 font-semibold text-slate-800">
          <input
            type="checkbox"
            className="h-5 w-5 accent-brand-700"
            checked={routineEnabled}
            onChange={(event) =>
              update(
                "routine",
                event.target.checked ? { ...DEFAULT_ROUTINE } : null,
              )
            }
          />
          {t("onboarding.routineToggle")}
        </label>

        {routineEnabled && (
          <div className="mt-5 space-y-5 border-t border-slate-200 pt-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="field-label" htmlFor={`${idPrefix}-wake`}>
                  {t("profile.wakeTime")}
                </label>
                <input
                  id={`${idPrefix}-wake`}
                  className="field-input"
                  type="time"
                  required
                  value={routine.wake_time || ""}
                  onChange={(event) =>
                    updateRoutine("wake_time", event.target.value)
                  }
                />
              </div>
              <div>
                <label className="field-label" htmlFor={`${idPrefix}-sleep`}>
                  {t("profile.sleepTime")}
                </label>
                <input
                  id={`${idPrefix}-sleep`}
                  className="field-input"
                  type="time"
                  required
                  value={routine.sleep_time || ""}
                  onChange={(event) =>
                    updateRoutine("sleep_time", event.target.value)
                  }
                />
              </div>
              <div>
                <label className="field-label" htmlFor={`${idPrefix}-commute`}>
                  {t("profile.commuteStart")}
                </label>
                <input
                  id={`${idPrefix}-commute`}
                  className="field-input"
                  type="time"
                  required
                  value={routine.commute_start || ""}
                  onChange={(event) =>
                    updateRoutine("commute_start", event.target.value)
                  }
                />
              </div>
              <div>
                <label
                  className="field-label"
                  htmlFor={`${idPrefix}-commute-duration`}
                >
                  {t("profile.commuteDuration")}
                </label>
                <input
                  id={`${idPrefix}-commute-duration`}
                  className="field-input"
                  type="number"
                  inputMode="numeric"
                  min="5"
                  max="240"
                  required
                  value={routine.commute_duration_minutes ?? ""}
                  onChange={(event) =>
                    updateRoutine(
                      "commute_duration_minutes",
                      event.target.value,
                    )
                  }
                />
              </div>
            </div>
            <div>
              <label className="field-label" htmlFor={`${idPrefix}-mode`}>
                {t("profile.travelMode")}
              </label>
              <select
                id={`${idPrefix}-mode`}
                className="field-input"
                value={routine.travel_mode || "car"}
                onChange={(event) =>
                  updateRoutine("travel_mode", event.target.value)
                }
              >
                {MODES.map((mode) => (
                  <option key={mode} value={mode}>
                    {t(`profile.mode.${mode}`)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="field-label" htmlFor={`${idPrefix}-work`}>
                {t("profile.workArea")}{" "}
                <span className="font-normal text-slate-600">
                  ({t("common.optional")})
                </span>
              </label>
              <input
                id={`${idPrefix}-work`}
                className="field-input"
                type="text"
                maxLength={128}
                value={routine.work_area || ""}
                placeholder={t("profile.workAreaPlaceholder")}
                onChange={(event) =>
                  updateRoutine("work_area", event.target.value)
                }
              />
            </div>
            <div className="rounded-xl bg-slate-50 p-4">
              <label className="flex min-h-11 cursor-pointer items-center gap-3 font-semibold text-slate-800">
                <input
                  type="checkbox"
                  className="h-5 w-5 accent-brand-700"
                  checked={outdoorEnabled}
                  onChange={(event) =>
                    updateRoutine(
                      "outdoor_activity",
                      event.target.checked
                        ? { type: "run", time: "07:00", duration_minutes: 30 }
                        : null,
                    )
                  }
                />
                {t("profile.outdoorToggle")}
              </label>
              {outdoorEnabled && (
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  <div>
                    <label
                      className="field-label"
                      htmlFor={`${idPrefix}-activity`}
                    >
                      {t("profile.outdoorType")}
                    </label>
                    <select
                      id={`${idPrefix}-activity`}
                      className="field-input"
                      value={routine.outdoor_activity.type || "run"}
                      onChange={(event) =>
                        updateOutdoor("type", event.target.value)
                      }
                    >
                      {ACTIVITIES.map((activity) => (
                        <option key={activity} value={activity}>
                          {t(`profile.activity.${activity}`)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label
                      className="field-label"
                      htmlFor={`${idPrefix}-activity-time`}
                    >
                      {t("profile.outdoorTime")}
                    </label>
                    <input
                      id={`${idPrefix}-activity-time`}
                      className="field-input"
                      type="time"
                      required
                      value={routine.outdoor_activity.time || ""}
                      onChange={(event) =>
                        updateOutdoor("time", event.target.value)
                      }
                    />
                  </div>
                  <div>
                    <label
                      className="field-label"
                      htmlFor={`${idPrefix}-activity-duration`}
                    >
                      {t("profile.outdoorDuration")}
                    </label>
                    <input
                      id={`${idPrefix}-activity-duration`}
                      className="field-input"
                      type="number"
                      inputMode="numeric"
                      min="5"
                      max="300"
                      required
                      value={routine.outdoor_activity.duration_minutes ?? ""}
                      onChange={(event) =>
                        updateOutdoor("duration_minutes", event.target.value)
                      }
                    />
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </section>

      <label className="flex min-h-11 cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-4 font-semibold text-slate-800">
        <input
          type="checkbox"
          className="mt-0.5 h-5 w-5 shrink-0 accent-brand-700"
          checked={Boolean(value.purifier_flag)}
          onChange={(event) => update("purifier_flag", event.target.checked)}
        />
        {t("profile.purifier")}
      </label>

      <fieldset>
        <legend className="font-bold text-brand-900">
          {t("profile.sensitivityTitle")}
        </legend>
        <p className="mt-1 text-sm text-slate-600">
          {t("profile.sensitivityDescription")}
        </p>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          {SENSITIVITIES.map((flag) => (
            <label
              key={flag}
              className="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              <input
                type="checkbox"
                className="h-5 w-5 accent-brand-700"
                checked={(value.sensitivity_flags || []).includes(flag)}
                onChange={() => toggleSensitivity(flag)}
              />
              {t(`profile.sensitivity.${flag}`)}
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  );
}

ProfileForm.propTypes = {
  value: PropTypes.object.isRequired,
  onChange: PropTypes.func.isRequired,
  idPrefix: PropTypes.string,
  onLanguageChange: PropTypes.func,
};
