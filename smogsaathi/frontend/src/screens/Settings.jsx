import PropTypes from "prop-types";
import { useEffect, useState } from "react";
import { api } from "../api.js";
import { formatDateTime } from "../format.js";
import { useLanguage } from "../i18n.js";
import ScreenHeader from "../components/ScreenHeader.jsx";
import LocationFields from "../components/LocationFields.jsx";
import { isValidLocation } from "../location-utils.js";
import ProfileForm from "../components/ProfileForm.jsx";
import { DEFAULT_ROUTINE, profilePayload } from "../profile-utils.js";
import ConsentDetails from "../components/ConsentDetails.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Icon from "../components/Icon.jsx";

export default function Settings({ profile, onSave, onDeleted }) {
  const { language, setLanguage, t } = useLanguage();
  const [location, setLocation] = useState(profile.location);
  const [preferences, setPreferences] = useState(() => ({
    language: profile.language || language,
    routine: profile.routine
      ? { ...DEFAULT_ROUTINE, ...profile.routine }
      : null,
    purifier_flag: Boolean(profile.purifier_flag),
    sensitivity_flags: profile.sensitivity_flags || [],
  }));
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [validationError, setValidationError] = useState("");
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  useEffect(() => {
    // Preserve unsaved drafts: language toggles and background profile
    // refreshes must not wipe edits. Sync only while the form is clean.
    if (dirty) return;
    setLocation(profile.location);
    setPreferences({
      language: profile.language || language,
      routine: profile.routine
        ? { ...DEFAULT_ROUTINE, ...profile.routine }
        : null,
      purifier_flag: Boolean(profile.purifier_flag),
      sensitivity_flags: profile.sensitivity_flags || [],
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [profile, dirty]);

  const editLocation = (next) => {
    setLocation(next);
    setDirty(true);
    setSaveSuccess(false);
  };

  const editPreferences = (next) => {
    setPreferences(next);
    setDirty(true);
    setSaveSuccess(false);
  };

  useEffect(() => {
    setPreferences((current) => ({ ...current, language }));
  }, [language]);

  const save = async (event) => {
    event.preventDefault();
    setSaveError(null);
    setSaveSuccess(false);
    setValidationError("");
    if (!isValidLocation(location)) {
      setValidationError(t("errors.invalidCoordinates"));
      return;
    }
    setSaving(true);
    try {
      await onSave(
        profilePayload(preferences, location, t("onboarding.selectedLocation")),
      );
      setSaveSuccess(true);
      setDirty(false);
    } catch (error) {
      setSaveError(error);
    } finally {
      setSaving(false);
    }
  };

  const downloadData = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const { blob, filename } = await api.exportData(language);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      setExportError(error);
    } finally {
      setExporting(false);
    }
  };

  const deleteData = async () => {
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.deleteAccount(language);
      localStorage.clear();
      onDeleted();
    } catch (error) {
      setDeleteError(error);
      setDeleting(false);
      setConfirmDelete(false);
    }
  };

  return (
    <div className="page-shell max-w-3xl">
      <ScreenHeader
        title={t("settings.title")}
        subtitle={t("settings.subtitle")}
      />

      <form onSubmit={save} className="space-y-6">
        <section className="card" aria-labelledby="settings-location-heading">
          <h2 id="settings-location-heading" className="section-title mb-5">
            {t("settings.locationSection")}
          </h2>
          <LocationFields
            value={location}
            onChange={editLocation}
            idPrefix="settings-location"
            compact
          />
        </section>

        <section className="card" aria-labelledby="settings-profile-heading">
          <h2 id="settings-profile-heading" className="section-title mb-5">
            {t("settings.profileSection")}
          </h2>
          <ProfileForm
            value={preferences}
            onChange={editPreferences}
            onLanguageChange={setLanguage}
            idPrefix="settings-profile"
          />
        </section>

        {validationError && (
          <p className="text-sm font-semibold text-red-800" role="alert">
            {validationError}
          </p>
        )}
        <ErrorBanner error={saveError} />
        <div className="flex flex-wrap items-center gap-4">
          <button type="submit" className="btn-primary" disabled={saving}>
            {saving ? t("common.saving") : t("common.save")}
          </button>
          {saveSuccess && (
            <p
              className="flex items-center gap-2 text-sm font-bold text-green-800"
              role="status"
            >
              <Icon name="check" size={18} />
              {t("settings.saveSuccess")}
            </p>
          )}
        </div>
      </form>

      <section className="card mt-8" aria-labelledby="consent-details-heading">
        <h2 id="consent-details-heading" className="section-title">
          {t("settings.consentTitle")}
        </h2>
        <p className="mt-2 text-sm font-semibold text-slate-700">
          {profile.consent_at
            ? t("settings.consentGivenAt", {
                date: formatDateTime(profile.consent_at, language),
              })
            : t("settings.consentNotGiven")}
        </p>
        <div className="mt-4">
          <ConsentDetails />
        </div>
      </section>

      <section className="card mt-6" aria-labelledby="export-heading">
        <div className="flex items-start gap-3">
          <Icon name="download" className="mt-0.5 shrink-0 text-brand-700" />
          <div>
            <h2 id="export-heading" className="section-title">
              {t("settings.exportTitle")}
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              {t("settings.exportBody")}
            </p>
          </div>
        </div>
        <button
          type="button"
          className="btn-secondary mt-4"
          onClick={downloadData}
          disabled={exporting}
        >
          <Icon name="download" size={18} />
          {exporting ? t("settings.exporting") : t("settings.exportButton")}
        </button>
        <ErrorBanner error={exportError} className="mt-4" />
      </section>

      <section
        className="card mt-6 border-red-200"
        aria-labelledby="delete-heading"
      >
        <div className="flex items-start gap-3">
          <Icon name="trash" className="mt-0.5 shrink-0 text-red-700" />
          <div>
            <h2 id="delete-heading" className="section-title text-red-900">
              {t("settings.deleteTitle")}
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              {t("settings.deleteBody")}
            </p>
          </div>
        </div>
        <button
          type="button"
          className="btn-danger mt-4"
          onClick={() => setConfirmDelete(true)}
        >
          <Icon name="trash" size={18} />
          {t("settings.deleteButton")}
        </button>
        <ErrorBanner error={deleteError} className="mt-4" />
      </section>

      {confirmDelete && (
        <ConfirmDialog
          title={t("settings.deleteConfirmTitle")}
          warning={t("settings.deleteWarning")}
          confirmLabel={
            deleting
              ? t("settings.deleting")
              : t("settings.deleteConfirmButton")
          }
          cancelLabel={t("common.cancel")}
          onConfirm={deleteData}
          onCancel={() => setConfirmDelete(false)}
          busy={deleting}
        />
      )}
    </div>
  );
}

Settings.propTypes = {
  profile: PropTypes.object.isRequired,
  onSave: PropTypes.func.isRequired,
  onDeleted: PropTypes.func.isRequired,
};
