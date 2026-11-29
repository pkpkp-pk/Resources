import PropTypes from "prop-types";
import { useEffect, useState } from "react";
import { useLanguage } from "../i18n.js";
import LocationFields from "../components/LocationFields.jsx";
import { isValidLocation } from "../location-utils.js";
import ProfileForm from "../components/ProfileForm.jsx";
import { DEFAULT_ROUTINE, profilePayload } from "../profile-utils.js";
import ConsentDetails from "../components/ConsentDetails.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Icon from "../components/Icon.jsx";

export default function Onboarding({ initialProfile, onComplete }) {
  const { language, setLanguage, t } = useLanguage();
  const [step, setStep] = useState(initialProfile?.location ? 2 : 1);
  const [location, setLocation] = useState(
    () => initialProfile?.location || { lat: "", lon: "", label: "" },
  );
  const [preferences, setPreferences] = useState(() => ({
    language: initialProfile?.language || language,
    routine: initialProfile?.routine
      ? { ...DEFAULT_ROUTINE, ...initialProfile.routine }
      : null,
    purifier_flag: Boolean(initialProfile?.purifier_flag),
    sensitivity_flags: initialProfile?.sensitivity_flags || [],
  }));
  const [consent, setConsent] = useState(Boolean(initialProfile?.consent_at));
  const [error, setError] = useState(null);
  const [validationError, setValidationError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setPreferences((current) => ({ ...current, language }));
  }, [language]);

  const nextStep = () => {
    setValidationError("");
    if (!isValidLocation(location)) {
      setValidationError(t("errors.locationRequired"));
      return;
    }
    setStep(2);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    setValidationError("");
    if (!isValidLocation(location)) {
      setStep(1);
      setValidationError(t("errors.invalidCoordinates"));
      return;
    }
    if (!consent) {
      setValidationError(t("errors.consentRequired"));
      return;
    }
    if (!event.currentTarget.reportValidity()) return;

    setSaving(true);
    try {
      const payload = profilePayload(
        preferences,
        location,
        t("onboarding.selectedLocation"),
      );
      await onComplete(payload);
    } catch (requestError) {
      setError(requestError);
      setSaving(false);
    }
  };

  return (
    <div className="page-shell max-w-2xl pb-12">
      <div className="mb-6">
        <p className="text-sm font-bold text-brand-700">
          {t("onboarding.step", { current: step, total: 2 })}
        </p>
        <div className="mt-2 flex gap-2" aria-hidden="true">
          <span className="h-1.5 flex-1 rounded-full bg-brand-700" />
          <span
            className={`h-1.5 flex-1 rounded-full ${step === 2 ? "bg-brand-700" : "bg-slate-200"}`}
          />
        </div>
      </div>

      {step === 1 ? (
        <section className="card">
          <h1 className="page-title">{t("onboarding.locationTitle")}</h1>
          <p className="page-subtitle mb-6">{t("onboarding.locationBody")}</p>
          <LocationFields
            value={location}
            onChange={setLocation}
            idPrefix="onboarding-location"
          />
          {validationError && (
            <p className="mt-4 text-sm font-semibold text-red-800" role="alert">
              {validationError}
            </p>
          )}
          <button
            type="button"
            className="btn-primary mt-6 w-full"
            onClick={nextStep}
          >
            {t("common.continue")}
            <Icon name="arrow" size={18} />
          </button>
        </section>
      ) : (
        <form className="space-y-5" onSubmit={submit} noValidate={false}>
          <section className="card">
            <h1 className="page-title">{t("onboarding.consentTitle")}</h1>
            <p className="page-subtitle mb-6">{t("onboarding.consentBody")}</p>
            <ProfileForm
              value={preferences}
              onChange={setPreferences}
              onLanguageChange={setLanguage}
              idPrefix="onboarding-profile"
            />
          </section>

          <section
            className="card border-brand-100"
            aria-labelledby="consent-heading"
          >
            <h2 id="consent-heading" className="section-title mb-3">
              {t("settings.consentTitle")}
            </h2>
            <ConsentDetails />
            <label className="mt-5 flex cursor-pointer items-start gap-3 rounded-xl border-2 border-brand-700 bg-brand-50 p-4 font-bold leading-6 text-brand-900">
              <input
                type="checkbox"
                className="mt-0.5 h-5 w-5 shrink-0 accent-brand-700"
                checked={consent}
                onChange={(event) => setConsent(event.target.checked)}
                required
              />
              {t("onboarding.consentLabel")}
            </label>
          </section>

          {validationError && (
            <p className="text-sm font-semibold text-red-800" role="alert">
              {validationError}
            </p>
          )}
          <ErrorBanner error={error} />
          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-between">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => setStep(1)}
              disabled={saving}
            >
              <Icon name="back" size={18} />
              {t("common.back")}
            </button>
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? t("onboarding.creating") : t("onboarding.finish")}
              {!saving && <Icon name="arrow" size={18} />}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

Onboarding.propTypes = {
  initialProfile: PropTypes.object,
  onComplete: PropTypes.func.isRequired,
};
