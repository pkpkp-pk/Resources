import PropTypes from "prop-types";
import { useLanguage } from "../i18n.js";

export default function LoadingState({ label, compact = false }) {
  const { t } = useLanguage();
  return (
    <div
      className={`flex items-center justify-center gap-3 text-slate-700 ${compact ? "py-5" : "min-h-48 py-12"}`}
      role="status"
    >
      <span
        className="h-5 w-5 animate-spin rounded-full border-2 border-brand-200 border-t-brand-700"
        aria-hidden="true"
      />
      <span className="text-sm font-medium">
        {label || t("common.loading")}
      </span>
    </div>
  );
}

LoadingState.propTypes = { label: PropTypes.string, compact: PropTypes.bool };
