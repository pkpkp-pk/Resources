import { useState } from 'react';
import { useLanguage } from '../i18n.js';
import { api } from '../api.js';
import Icon from './Icon.jsx';

export const CITY_PRESETS = [
  { key: 'delhi', label: 'Delhi', lat: 28.6139, lon: 77.209 },
  { key: 'gurugram', label: 'Gurugram', lat: 28.4595, lon: 77.0266 },
  { key: 'noida', label: 'Noida', lat: 28.5355, lon: 77.391 },
];

export function isValidLocation(location) {
  if (!location || location.lat === '' || location.lon === '' || location.lat === null || location.lon === null) return false;
  const lat = Number(location.lat);
  const lon = Number(location.lon);
  return Number.isFinite(lat) && Number.isFinite(lon) && lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180;
}

export function normalizeLocation(location, fallbackLabel) {
  return {
    lat: Number(location.lat),
    lon: Number(location.lon),
    label: location.label?.trim() || fallbackLabel,
  };
}

export default function LocationFields({ value, onChange, idPrefix = 'location', compact = false }) {
  const { t, language } = useLanguage();
  const [locating, setLocating] = useState(false);
  const [geoError, setGeoError] = useState(null);
  const [resolving, setResolving] = useState(false);
  const [resolveError, setResolveError] = useState(null);

  const update = (field, next) => onChange({ ...value, [field]: next });

  const resolveArea = async () => {
    const query = value.label?.trim();
    if (!query || resolving) return;
    setResolving(true);
    setResolveError(null);
    try {
      const hit = await api.resolveArea(query, language);
      onChange({ lat: hit.lat, lon: hit.lon, label: hit.label || query });
    } catch (error) {
      setResolveError(error.status === 404 ? t('errors.areaNotFound') : t('errors.areaResolveFailed'));
    } finally {
      setResolving(false);
    }
  };

  const detectLocation = () => {
    setGeoError(null);
    if (!navigator.geolocation) {
      setGeoError(t('errors.geolocationUnsupported'));
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        onChange({
          lat: Number(position.coords.latitude.toFixed(6)),
          lon: Number(position.coords.longitude.toFixed(6)),
          label: value.label?.trim() || t('onboarding.currentLocation'),
        });
        setLocating(false);
      },
      () => {
        setGeoError(t('errors.geolocationFailed'));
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
            <p className="text-sm leading-6 text-slate-700">{t('onboarding.locationReason')}</p>
            <button type="button" className="btn-primary mt-3 w-full sm:w-auto" onClick={detectLocation} disabled={locating}>
              <Icon name="location" size={18} />
              {locating ? t('onboarding.locating') : t('onboarding.useLocation')}
            </button>
          </div>
        </div>
        {geoError && <p className="mt-3 text-sm font-medium text-red-800" role="alert">{geoError}</p>}
      </div>

      {!compact && <p className="text-sm font-bold text-slate-800">{t('onboarding.manualTitle')}</p>}
      <div>
        <label className="field-label" htmlFor={`${idPrefix}-label`}>{t('onboarding.areaLabel')}</label>
        <div className="flex gap-2">
          <input
            id={`${idPrefix}-label`}
            className="field-input"
            type="text"
            value={value.label || ''}
            onChange={(event) => { update('label', event.target.value); setResolveError(null); }}
            onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); resolveArea(); } }}
            placeholder={t('onboarding.areaPlaceholder')}
            autoComplete="off"
            maxLength={160}
          />
          <button
            type="button"
            className="btn-primary shrink-0"
            onClick={resolveArea}
            disabled={resolving || !value.label?.trim()}
          >
            {resolving ? t('onboarding.findingArea') : t('onboarding.findArea')}
          </button>
        </div>
        {resolveError && <p className="mt-2 text-sm font-medium text-red-800" role="alert">{resolveError}</p>}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-lat`}>{t('onboarding.latitude')}</label>
          <input
            id={`${idPrefix}-lat`}
            className="field-input"
            type="number"
            inputMode="decimal"
            step="any"
            min="-90"
            max="90"
            required
            value={value.lat ?? ''}
            onChange={(event) => update('lat', event.target.value)}
          />
        </div>
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-lon`}>{t('onboarding.longitude')}</label>
          <input
            id={`${idPrefix}-lon`}
            className="field-input"
            type="number"
            inputMode="decimal"
            step="any"
            min="-180"
            max="180"
            required
            value={value.lon ?? ''}
            onChange={(event) => update('lon', event.target.value)}
          />
        </div>
      </div>

      <fieldset>
        <legend className="field-label">{t('onboarding.presets')}</legend>
        <div className="grid grid-cols-3 gap-2">
          {CITY_PRESETS.map((city) => {
            const selected = Number(value.lat) === city.lat && Number(value.lon) === city.lon;
            return (
              <button
                key={city.key}
                type="button"
                aria-pressed={selected}
                className={`min-h-11 rounded-xl border px-2 py-2 text-sm font-bold transition ${selected ? 'border-brand-700 bg-brand-100 text-brand-900' : 'border-slate-300 bg-white text-slate-700 hover:border-brand-600 hover:bg-brand-50'}`}
                onClick={() => onChange({ lat: city.lat, lon: city.lon, label: t(`city.${city.key}`) })}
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
