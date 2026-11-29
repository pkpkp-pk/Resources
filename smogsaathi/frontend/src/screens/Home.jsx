import PropTypes from "prop-types";
import { useEffect, useState } from "react";
import { api } from "../api.js";
import {
  getAqiCategoryLabel,
  getAqiColor,
  getAqiTextColor,
  getDataStatusLabel,
  normalizeAqiCategory,
} from "../aqi.js";
import { formatDateTime, formatNumber } from "../format.js";
import { useLanguage } from "../i18n.js";
import ScreenHeader from "../components/ScreenHeader.jsx";
import DataStatusBadge from "../components/DataStatusBadge.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import LoadingState from "../components/LoadingState.jsx";
import Icon from "../components/Icon.jsx";

function SourceTime({ source, timestamp, language, className = "" }) {
  const { t } = useLanguage();
  return (
    <div className={`meta-text space-y-0.5 ${className}`}>
      <p>
        <span className="font-semibold">{t("common.source")}:</span>{" "}
        {source || t("common.notAvailable")}
      </p>
      {timestamp && (
        <p>
          <span className="font-semibold">{t("common.observed")} (IST):</span>{" "}
          {formatDateTime(timestamp, language)}
        </p>
      )}
    </div>
  );
}

function CurrentAirCard({ data, language }) {
  const { t } = useLanguage();
  const reading = data?.reading;
  const station = data?.station;
  const weather = data?.weather;
  const unavailable = data?.data_status?.status === "Unavailable" || !reading;
  const color = getAqiColor(reading?.aqi_category);
  const textColor = getAqiTextColor(reading?.aqi_category);
  const airQualityClass = (
    normalizeAqiCategory(reading?.aqi_category) || "unknown"
  )
    .toLowerCase()
    .replaceAll(" ", "-");
  const weatherClass = String(weather?.condition || "")
    .toLowerCase()
    .replace(/[^a-z]+/g, "-");

  return (
    <section
      className="card air-card overflow-hidden p-0"
      aria-labelledby="current-air-heading"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <h2 id="current-air-heading" className="section-title">
          {t("home.currentAir")}
        </h2>
        <DataStatusBadge dataStatus={data?.data_status} />
      </div>

      {unavailable ? (
        <div className="p-5">
          <div className="rounded-xl border border-slate-300 bg-slate-100 p-5 text-slate-900">
            <div className="flex items-start gap-3">
              <Icon name="info" className="mt-0.5 shrink-0 text-slate-700" />
              <div>
                <h3 className="font-bold">{t("data.unavailableTitle")}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-700">
                  {t("data.unavailableBody")}
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <>
          <div
            className={`air-hero air-hero--${airQualityClass} weather--${weatherClass} relative overflow-hidden p-5 sm:p-7`}
            style={{ backgroundColor: color, color: textColor }}
          >
            <span
              className="air-particle air-particle--one"
              aria-hidden="true"
            />
            <span
              className="air-particle air-particle--two"
              aria-hidden="true"
            />
            <span
              className="air-particle air-particle--three"
              aria-hidden="true"
            />
            <span
              className="air-particle air-particle--four"
              aria-hidden="true"
            />
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-sm font-bold uppercase tracking-wide">
                  {t("aqi.label")}
                </p>
                <p className="mt-1 text-6xl font-extrabold leading-none tracking-tight sm:text-7xl">
                  {formatNumber(reading.aqi, language, 0) ?? "—"}
                </p>
                <p className="mt-3 text-2xl font-extrabold">
                  {getAqiCategoryLabel(reading.aqi_category, t)}
                </p>
              </div>
              <div className="flex flex-col items-start gap-2 sm:items-end">
                <span className="tag border border-current bg-white/15">
                  {reading.aqi_origin === "computed"
                    ? t("aqi.computedBadge")
                    : t("aqi.official")}
                </span>
                {reading.dominant_pollutant && (
                  <p className="text-sm font-semibold">
                    {t("aqi.dominantPollutant")}: {reading.dominant_pollutant}
                  </p>
                )}
              </div>
            </div>
          </div>

          <div className="space-y-5 p-5">
            <div>
              <h3 className="text-sm font-bold text-slate-800">
                {t("home.pollutants")}
              </h3>
              <div className="mt-3 grid grid-cols-2 gap-3">
                {[
                  ["pm25", "aqi.pm25"],
                  ["pm10", "aqi.pm10"],
                ].map(([field, key]) => (
                  <div key={field} className="rounded-xl bg-slate-50 p-4">
                    <p className="text-sm font-semibold text-slate-700">
                      {t(key)}
                    </p>
                    <p className="mt-1 text-2xl font-bold text-slate-950">
                      {formatNumber(reading[field], language) ?? "—"}
                      <span className="ml-1 text-xs font-medium text-slate-600">
                        {t("aqi.micrograms")}
                      </span>
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-4">
              <div className="flex items-start gap-3">
                <Icon
                  name="location"
                  className="mt-0.5 shrink-0 text-brand-700"
                />
                <div>
                  <h3 className="text-sm font-bold text-slate-800">
                    {t("home.station")}
                  </h3>
                  <p className="mt-1 font-semibold text-slate-900">
                    {station?.name || t("common.notAvailable")}
                  </p>
                  <p className="mt-0.5 text-sm text-slate-600">
                    {[
                      station?.city,
                      station?.distance_km !== null &&
                      station?.distance_km !== undefined
                        ? t("home.stationDistance", {
                            distance: formatNumber(
                              station.distance_km,
                              language,
                            ),
                          })
                        : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
              </div>
              <SourceTime
                source={reading.source || station?.source}
                timestamp={reading.observed_at}
                language={language}
                className="mt-3 border-t border-slate-200 pt-3"
              />
            </div>
          </div>
        </>
      )}

      {weather && (
        <div className="border-t border-slate-200 bg-slate-50 p-5">
          <div className="flex items-center gap-2">
            <Icon name="wind" className="text-brand-700" />
            <h3 className="text-sm font-bold text-slate-800">
              {t("weather.title")}
            </h3>
          </div>
          <div className="mt-3 grid grid-cols-3 gap-3">
            <div>
              <p className="text-xs text-slate-600">
                {t("weather.temperature")}
              </p>
              <p className="mt-1 font-bold text-slate-900">
                {formatNumber(weather.temp_c, language) ?? "—"} °C
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-600">{t("weather.humidity")}</p>
              <p className="mt-1 font-bold text-slate-900">
                {formatNumber(weather.humidity_pct, language) ?? "—"}%
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-600">{t("weather.condition")}</p>
              <p className="mt-1 font-bold text-slate-900">
                {weather.condition || "—"}
              </p>
            </div>
          </div>
          <SourceTime
            source={weather.source}
            timestamp={weather.observed_at}
            language={language}
            className="mt-3"
          />
        </div>
      )}

      <div className="flex items-start gap-2.5 border-t border-amber-300 bg-amber-50 px-5 py-3 text-sm font-semibold leading-6 text-amber-950">
        <Icon name="info" size={18} className="mt-1 shrink-0" />
        <p>{t("notice.notPersonal")}</p>
      </div>
    </section>
  );
}

function InsightsCard({ data, language }) {
  const { t } = useLanguage();
  const context = data?.context;
  const recommendations = data?.recommendations?.slice(0, 3) || [];

  return (
    <section className="card insights-card" aria-labelledby="insights-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="insights-heading" className="section-title">
            {t("home.intelligence")}
          </h2>
          <p className="meta-text mt-1">
            {data?.explanation_source === "gemini"
              ? t("home.originGemini")
              : t("home.originTemplate")}
          </p>
        </div>
        <DataStatusBadge dataStatus={data?.data_status} />
      </div>

      {context && (
        <div className="mt-5 rounded-xl bg-slate-50 p-4">
          <h3 className="text-xs font-bold uppercase tracking-wide text-slate-600">
            {t("home.context")}
          </h3>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <span className="font-semibold text-slate-900">
              {context.station_name || t("common.notAvailable")}
            </span>
            {context.aqi !== null && context.aqi !== undefined && (
              <span
                className="tag"
                style={{
                  backgroundColor: getAqiColor(context.aqi_category),
                  color: getAqiTextColor(context.aqi_category),
                }}
              >
                {t("aqi.label")} {formatNumber(context.aqi, language, 0)} ·{" "}
                {getAqiCategoryLabel(context.aqi_category, t)}
              </span>
            )}
          </div>
          <SourceTime
            source={context.source}
            timestamp={context.observed_at}
            language={language}
            className="mt-2"
          />
        </div>
      )}

      {data?.detected && (
        <div className="mt-5">
          <h3 className="text-sm font-bold text-slate-800">
            {t("home.detected")}
          </h3>
          <p className="mt-2 leading-7 text-slate-700">{data.detected}</p>
        </div>
      )}

      <div className="mt-6">
        <h3 className="text-sm font-bold text-slate-800">
          {t("home.recommendations")}
        </h3>
        {recommendations.length ? (
          <ol className="mt-3 space-y-4">
            {recommendations.map((recommendation, index) => (
              <li
                key={`${recommendation.action_code || recommendation.rule_id}-${index}`}
                className="rounded-xl border border-brand-100 bg-brand-50 p-4"
              >
                <div className="flex items-start gap-3">
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-700 text-sm font-bold text-white">
                    {index + 1}
                  </span>
                  <div className="min-w-0">
                    <h4 className="font-bold leading-6 text-brand-900">
                      {recommendation.title}
                    </h4>
                    <p className="mt-1.5 text-sm leading-6 text-slate-700">
                      {recommendation.detail}
                    </p>
                    <dl className="mt-3 space-y-1 text-xs leading-5 text-slate-600">
                      <div>
                        <dt className="inline font-semibold">
                          {t("home.rule")}:
                        </dt>{" "}
                        <dd className="inline break-words">
                          {recommendation.rule_id} · {t("home.version")}{" "}
                          {recommendation.version}
                        </dd>
                      </div>
                      {recommendation.source_citation && (
                        <div>
                          <dt className="inline font-semibold">
                            {t("home.citation")}:
                          </dt>{" "}
                          <dd className="inline break-words">
                            {recommendation.source_citation}
                          </dd>
                        </div>
                      )}
                      <div>
                        <dt className="inline font-semibold">
                          {t("home.dataTimestamp")}:
                        </dt>{" "}
                        <dd className="inline">
                          {formatDateTime(
                            recommendation.data_timestamp,
                            language,
                          ) || t("common.notAvailable")}
                        </dd>
                      </div>
                    </dl>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 text-sm leading-6 text-slate-600">
            {t("home.noRecommendations")}
          </p>
        )}
      </div>
    </section>
  );
}

function StationsCard({ data, language }) {
  const { t } = useLanguage();
  const stations = data?.stations || [];
  return (
    <section className="card stations-card" aria-labelledby="stations-heading">
      <h2 id="stations-heading" className="section-title">
        {t("home.nearbyStations")}
      </h2>
      {stations.length ? (
        <ul className="mt-4 divide-y divide-slate-200">
          {stations.slice(0, 6).map((station) => (
            <li key={station.id} className="py-4 first:pt-0 last:pb-0">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="font-bold text-slate-900">{station.name}</h3>
                  <p className="mt-1 text-sm text-slate-600">
                    {station.city} ·{" "}
                    {t("home.stationDistance", {
                      distance: formatNumber(station.distance_km, language),
                    })}
                  </p>
                </div>
                {station.latest?.aqi !== null &&
                  station.latest?.aqi !== undefined && (
                    <span
                      className="tag"
                      style={{
                        backgroundColor: getAqiColor(
                          station.latest.aqi_category,
                        ),
                        color: getAqiTextColor(station.latest.aqi_category),
                      }}
                    >
                      {t("aqi.label")}{" "}
                      {formatNumber(station.latest.aqi, language, 0)} ·{" "}
                      {getAqiCategoryLabel(station.latest.aqi_category, t)}
                    </span>
                  )}
              </div>
              {station.latest ? (
                <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
                  <span className="font-semibold">
                    {getDataStatusLabel(station.latest.status, t)}
                  </span>
                  <span>
                    {t("common.observed")} (IST):{" "}
                    {formatDateTime(station.latest.observed_at, language) ||
                      t("common.notAvailable")}
                  </span>
                  <span>
                    {t("common.source")}: {t("home.stationFeed")}
                  </span>
                </div>
              ) : (
                <p className="mt-2 text-sm text-slate-600">
                  {t("data.noReading")}
                </p>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-sm text-slate-600">{t("home.noStations")}</p>
      )}
    </section>
  );
}

export default function Home({ profile }) {
  const { language, t } = useLanguage();
  const [current, setCurrent] = useState(null);
  const [insights, setInsights] = useState(null);
  const [stations, setStations] = useState(null);
  const [errors, setErrors] = useState({});
  const [loading, setLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);
  const location = profile.location;

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setErrors({});
    const requests = [
      [
        "current",
        api.getCurrentAir(location, language, controller.signal),
        setCurrent,
      ],
      [
        "insights",
        api.getInsights(location, language, controller.signal),
        setInsights,
      ],
      [
        "stations",
        api.getStations(location, language, controller.signal),
        setStations,
      ],
    ];
    requests.forEach(([key, promise, setter]) => {
      promise
        .then((data) => setter(data))
        .catch((error) => {
          if (error.name !== "AbortError")
            setErrors((currentErrors) => ({ ...currentErrors, [key]: error }));
        });
    });
    Promise.allSettled(requests.map(([, promise]) => promise)).then(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [location, language, reloadKey]);

  const refresh = () => setReloadKey((value) => value + 1);

  return (
    <div className="page-shell">
      <ScreenHeader
        title={t("home.title")}
        subtitle={t("home.subtitle")}
        onRefresh={refresh}
        refreshing={loading}
      >
        <span className="hidden max-w-56 truncate rounded-full border border-brand-100 bg-white/80 px-3 py-2 text-sm font-semibold text-brand-800 shadow-sm lg:block">
          {location.label}
        </span>
      </ScreenHeader>
      {loading && !current && !insights ? (
        <LoadingState />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
          <div className="space-y-6">
            {errors.current && (
              <ErrorBanner error={errors.current} onRetry={refresh} />
            )}
            {current && <CurrentAirCard data={current} language={language} />}
            {errors.stations && (
              <ErrorBanner error={errors.stations} onRetry={refresh} />
            )}
            {stations && <StationsCard data={stations} language={language} />}
          </div>
          <div>
            {errors.insights && (
              <ErrorBanner error={errors.insights} onRetry={refresh} />
            )}
            {insights && <InsightsCard data={insights} language={language} />}
          </div>
        </div>
      )}
      <p className="mt-6 text-xs leading-5 text-slate-600">
        {t("notice.notMedical")}
      </p>
    </div>
  );
}

Home.propTypes = { profile: PropTypes.object.isRequired };
