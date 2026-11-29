import PropTypes from "prop-types";
import { useRef, useState } from "react";
import { useLanguage } from "../i18n.js";
import { api } from "../api.js";
import Icon from "./Icon.jsx";
import { CITY_PRESETS } from "../location-utils.js";

export default function LocationFields({
  value,
  onChange,
  idPrefix = "location",
  compact = false,
}) {
  const { t, language } = useLanguage();
  const [locating, setLocating] = useState(false);
  const [geoError, setGeoError] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [resolveError, setResolveError] = useState(null);
  // Generation counter: late async completions (geolocation, geocoding) are
  // ignored once the user makes a newer edit or starts a newer operation.
  const generation = useRef(0);

  const change = (next) => {
    generation.current += 1;
    onChange(next);
  };

  const update = (field, next) => change({ ...value, [field]: next });

  const resolveArea = async () => {
    const query = value.label?.trim();
    if (!query || resolving) return;
    const gen = ++generation.current;
    setResolving(true);
    setResolveError(null);
    try {
      const hit = await api.resolveArea(query, language);
      if (gen !== generation.current) return; // stale response, user moved on
      onChange({ lat: hit.lat, lon: hit.lon, label: hit.label || query });
    } catch (error) {
      if (gen !== generation.current) return;
      setResolveError(
        error.status === 404
          ? t("errors.areaNotFound")
          : t("errors.areaResolveFailed"),
      );
    } finally {
      if (gen === generation.current) setResolving(false);
    }
  };

  const detectLocation = () => {
    setGeoError(null);
    if (!navigator.geolocation) {
      setGeoError(t("errors.geolocationUnsupported"));
      return;
    }
    const gen = ++generation.current;
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (gen !== generation.current) return; // stale GPS fix
        onChange({
          lat: Number(position.coords.latitude.toFixed(6)),
          lon: Number(position.coords.longitude.toFixed(6)),
          label: value.label?.trim() || t("onboarding.currentLocation"),
        });
        setLocating(false);
      },
      () => {
        if (gen !== generation.current) return;
        setGeoError(t("errors.geolocationFailed"));
        setLocating(false);
      },
      { enableHighAccuracy: false, timeout: 12000, maximumAge: 300000 },
    );
  };

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-brand-100 bg-brand-50 p-4">
        <div className="flex items-start gap-3">
          <Icon name="location" className="mt-0.5 shrink-0 text-brand-700" />
          <div>
            <p className="text-sm leading-6 text-slate-700">
              {t("onboarding.locationReason")}
            </p>
            <button
              type="button"
              className="btn-primary mt-3 w-full sm:w-auto"
              onClick={detectLocation}
              disabled={locating}
            >
              <Icon name="location" size={18} />
              {locating
                ? t("onboarding.locating")
                : t("onboarding.useLocation")}
            </button>
          </div>
        </div>
        {geoError && (
          <p className="mt-3 text-sm font-medium text-red-800" role="alert">
            {geoError}
          </p>
        )}
      </div>

      {!compact && (
        <p className="text-sm font-bold text-slate-800">
          {t("onboarding.manualTitle")}
        </p>
      )}
      <div>
        <label className="field-label" htmlFor={`${idPrefix}-label`}>
          {t("onboarding.areaLabel")}
        </label>
        <div className="flex gap-2">
          <input
            id={`${idPrefix}-label`}
            className="field-input"
            type="text"
            value={value.label || ""}
            onChange={(event) => {
              update("label", event.target.value);
              setResolveError(null);
            }}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                resolveArea();
              }
            }}
            placeholder={t("onboarding.areaPlaceholder")}
            autoComplete="off"
            maxLength={160}
          />
          <button
            type="button"
            className="btn-primary shrink-0"
            onClick={resolveArea}
            disabled={resolving || !value.label?.trim()}
          >
            {resolving ? t("onboarding.findingArea") : t("onboarding.findArea")}
          </button>
        </div>
        {resolveError && (
          <p className="mt-2 text-sm font-medium text-red-800" role="alert">
            {resolveError}
          </p>
        )}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-lat`}>
            {t("onboarding.latitude")}
          </label>
          <input
            id={`${idPrefix}-lat`}
            className="field-input"
            type="number"
            inputMode="decimal"
            step="any"
            min="-90"
            max="90"
            required
            value={value.lat ?? ""}
            onChange={(event) => update("lat", event.target.value)}
          />
        </div>
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-lon`}>
            {t("onboarding.longitude")}
          </label>
          <input
            id={`${idPrefix}-lon`}
            className="field-input"
            type="number"
            inputMode="decimal"
            step="any"
            min="-180"
            max="180"
            required
            value={value.lon ?? ""}
            onChange={(event) => update("lon", event.target.value)}
          />
        </div>
      </div>

      <fieldset>
        <legend className="field-label">{t("onboarding.presets")}</legend>
        <div className="grid grid-cols-3 gap-2">
          {CITY_PRESETS.map((city) => {
            const selected =
              Number(value.lat) === city.lat && Number(value.lon) === city.lon;
            return (
              <button
                key={city.key}
                type="button"
                aria-pressed={selected}
                className={`min-h-11 rounded-xl border px-2 py-2 text-sm font-bold transition ${selected ? "border-brand-700 bg-brand-100 text-brand-900" : "border-slate-300 bg-white text-slate-700 hover:border-brand-600 hover:bg-brand-50"}`}
                onClick={() =>
                  change({
                    lat: city.lat,
                    lon: city.lon,
                    label: t(`city.${city.key}`),
                  })
                }
              >
                {t(`city.${city.key}`)}
              </button>
            );
          })}
        </div>
      </fieldset>
    </div>
  );
}

LocationFields.propTypes = {
  value: PropTypes.object,
  onChange: PropTypes.func.isRequired,
  idPrefix: PropTypes.string,
  compact: PropTypes.bool,
};
