import PropTypes from "prop-types";
import { useEffect, useState } from "react";
import { api } from "../api.js";
import { getAqiCategoryLabel, getAqiColor, getAqiTextColor } from "../aqi.js";
import { formatDateTime, formatClockTime } from "../format.js";
import { useLanguage } from "../i18n.js";
import ScreenHeader from "../components/ScreenHeader.jsx";
import DataStatusBadge from "../components/DataStatusBadge.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import LoadingState from "../components/LoadingState.jsx";
import Icon from "../components/Icon.jsx";

function PlanItem({ item, index, language, isLast }) {
  const { t } = useLanguage();
  const kind = ["routine", "commute", "outdoor", "sleep", "free"].includes(
    item.kind,
  )
    ? item.kind
    : "routine";
  return (
    <li className={`relative pl-8 ${index > 0 ? "pt-5" : ""}`}>
      {!isLast && (
        <span
          className={`absolute bottom-[-1.25rem] left-[7px] ${index > 0 ? "top-7" : "top-2"} w-px bg-slate-300`}
          aria-hidden="true"
        />
      )}
      <span
        className={`absolute left-0 ${index > 0 ? "top-6" : "top-1"} flex h-4 w-4 items-center justify-center rounded-full border-4 border-white ${item.conflict ? "bg-red-600" : "bg-brand-600"}`}
        aria-hidden="true"
      />
      <article
        className={`rounded-xl border p-4 ${item.conflict ? "border-red-400 bg-red-50" : "border-slate-200 bg-white"}`}
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-sm font-bold text-brand-800">
              {formatClockTime(item.start)}–{formatClockTime(item.end)}
            </p>
            <h3 className="mt-1 font-bold text-slate-900">{item.label}</h3>
          </div>
          <span
            className={`tag ${item.conflict ? "bg-red-100 text-red-900" : "bg-slate-100 text-slate-700"}`}
          >
            {t(`planner.kind.${kind}`)}
          </span>
        </div>

        {item.aqi_band && (
          <p className="mt-3 text-xs font-semibold text-slate-700">
            {t("planner.aqiBand")}:{" "}
            <span
              className="tag ml-1"
              style={{
                backgroundColor: getAqiColor(item.aqi_band),
                color: getAqiTextColor(item.aqi_band),
              }}
            >
              {getAqiCategoryLabel(item.aqi_band, t)}
            </span>
          </p>
        )}

        {item.conflict && (
          <div className="mt-3 border-t border-red-200 pt-3">
            <p className="flex items-center gap-2 text-sm font-bold text-red-900">
              <Icon name="alert" size={18} />
              {t("planner.conflict")}
            </p>
            {item.alternative && (
              <p className="mt-2 text-sm leading-6 text-slate-800">
                <span className="font-bold">{t("planner.alternative")}:</span>{" "}
                {item.alternative}
              </p>
            )}
          </div>
        )}
        <p className="meta-text mt-3 border-t border-slate-200/80 pt-2">
          {t("planner.itemTimestamp")}:{" "}
          {formatDateTime(item.data_timestamp, language) ||
            t("common.notAvailable")}
        </p>
      </article>
    </li>
  );
}

export default function Planner({ profile }) {
  const { language, t } = useLanguage();
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);
  const location = profile.location;

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    api
      .getPlan(location, language, controller.signal)
      .then(setPlan)
      .catch((requestError) => {
        if (requestError.name !== "AbortError") setError(requestError);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [location, language, reloadKey]);

  return (
    <div className="page-shell max-w-4xl">
      <ScreenHeader
        title={t("planner.title")}
        subtitle={t("planner.subtitle")}
        onRefresh={() => setReloadKey((value) => value + 1)}
        refreshing={loading}
      />
      {loading && !plan ? (
        <LoadingState />
      ) : (
        <>
          <ErrorBanner
            error={error}
            onRetry={() => setReloadKey((value) => value + 1)}
            className="mb-5"
          />
          {plan && (
            <>
              <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
                <DataStatusBadge dataStatus={plan.data_status} />
                <p className="meta-text">
                  {t("common.dataAsOf")} (IST):{" "}
                  {formatDateTime(plan.data_status?.as_of, language) ||
                    t("common.notAvailable")}
                </p>
              </div>
              {plan.assumption === "current_reading_applied_all_hours" && (
                <div className="mb-6 flex items-start gap-3 rounded-xl border border-blue-300 bg-blue-50 p-4 text-sm leading-6 text-blue-950">
                  <Icon name="info" className="mt-0.5 shrink-0" />
                  <p>{t("planner.assumption")}</p>
                </div>
              )}
              {plan.items?.length ? (
                <ol>
                  {plan.items.map((item, index) => (
                    <PlanItem
                      key={`${item.start}-${item.end}-${index}`}
                      item={item}
                      index={index}
                      language={language}
                      isLast={index === plan.items.length - 1}
                    />
                  ))}
                </ol>
              ) : (
                <div className="card text-center text-sm leading-6 text-slate-600">
                  {t("planner.noPlan")}
                </div>
              )}
            </>
          )}
        </>
      )}
      <p className="mt-6 text-xs leading-5 text-slate-600">
        {t("notice.notMedical")}
      </p>
    </div>
  );
}

Planner.propTypes = { profile: PropTypes.object.isRequired };
