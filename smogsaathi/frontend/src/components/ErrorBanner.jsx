import PropTypes from "prop-types";
import Icon from "./Icon.jsx";
import { useLanguage } from "../i18n.js";

export default function ErrorBanner({ error, onRetry, title, className = "" }) {
  const { t, language } = useLanguage();
  if (!error) return null;
  // Known API error codes are localized; unknown server text is shown only in
  // English, with a localized generic message otherwise (NFR-017).
  const key = error.code ? `errors.api.${error.code}` : null;
  const translated = key ? t(key) : null;
  const hasTranslation = translated && !translated.startsWith("errors.api.");
  const message = error.network
    ? t("errors.network")
    : hasTranslation
      ? translated
      : (language === "en" && error.message) || t("errors.generic");

  return (
    <div
      className={`rounded-xl border border-red-300 bg-red-50 p-4 text-red-950 ${className}`}
      role="alert"
    >
      <div className="flex items-start gap-3">
        <Icon name="alert" className="mt-0.5 shrink-0 text-red-700" />
        <div className="min-w-0 flex-1">
          <p className="font-bold">{title || t("common.errorTitle")}</p>
          <p className="mt-1 text-sm leading-6">{message}</p>
          {error.retryHint && (
            <p className="mt-2 text-sm font-semibold leading-6">
              {language === "en" ? error.retryHint : t("errors.retryLater")}
            </p>
          )}
          {onRetry && (
            <button
              type="button"
              className="btn-secondary mt-3 border-red-700 text-red-800 hover:bg-red-100"
              onClick={onRetry}
            >
              <Icon name="refresh" size={17} />
              {t("common.retry")}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

ErrorBanner.propTypes = {
  error: PropTypes.object,
  onRetry: PropTypes.func,
  title: PropTypes.string,
  className: PropTypes.string,
};
