const localeFor = (language) => (language === "hi" ? "hi-IN" : "en-IN");

export function formatDateTime(value, language) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat(localeFor(language), {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatTime(value, language) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat(localeFor(language), {
    timeZone: "Asia/Kolkata",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(date);
}

export function formatNumber(value, language, maximumFractionDigits = 1) {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value);
  return new Intl.NumberFormat(localeFor(language), {
    maximumFractionDigits,
  }).format(number);
}

export function formatAge(ageMinutes, t) {
  if (
    ageMinutes === null ||
    ageMinutes === undefined ||
    !Number.isFinite(Number(ageMinutes))
  )
    return null;
  const total = Math.max(0, Math.round(Number(ageMinutes)));
  if (total < 1) return t("data.freshNow");
  if (total < 60) return t("data.ageMinutes", { count: total });
  const hours = Math.floor(total / 60);
  if (hours >= 48) return t("data.ageDays", { count: Math.floor(hours / 24) });
  const minutes = total % 60;
  return minutes
    ? t("data.ageHoursMinutes", { hours, minutes })
    : t("data.ageHours", { count: hours });
}

export function formatClockTime(value) {
  return value || "—";
}
