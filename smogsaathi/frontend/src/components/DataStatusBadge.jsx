import PropTypes from "prop-types";
import { getDataStatusLabel } from "../aqi.js";
import { formatAge } from "../format.js";
import { useLanguage } from "../i18n.js";

const styles = {
  reliable: "border-green-700 bg-green-50 text-green-900",
  delayed: "border-amber-500 bg-amber-50 text-amber-950",
  incomplete: "border-amber-500 bg-amber-50 text-amber-950",
  unavailable: "border-slate-400 bg-slate-100 text-slate-800",
  unknown: "border-slate-400 bg-slate-100 text-slate-800",
};

export default function DataStatusBadge({
  dataStatus,
  showAge = true,
  className = "",
}) {
  const { t } = useLanguage();
  const key = String(dataStatus?.status || "").toLowerCase();
  const style = styles[key] || styles.unknown;
  const age = showAge ? formatAge(dataStatus?.age_minutes, t) : null;
  const threshold = dataStatus?.freshness_threshold_hours;

  return (
    <span
      className={`tag border ${style} ${className}`}
      title={
        threshold !== undefined
          ? t("data.threshold", { hours: threshold })
          : undefined
      }
    >
      <span className="h-2 w-2 rounded-full bg-current" aria-hidden="true" />
      <span>{getDataStatusLabel(dataStatus?.status, t)}</span>
      {age && <span className="font-medium">· {age}</span>}
    </span>
  );
}

DataStatusBadge.propTypes = {
  dataStatus: PropTypes.object,
  showAge: PropTypes.bool,
  className: PropTypes.string,
};
