export const AQI_COLORS = {
  Good: "#2E7D32",
  Satisfactory: "#558B2F",
  Moderate: "#F9A825",
  Poor: "#EF6C00",
  "Very Poor": "#C62828",
  Severe: "#7B1FA2",
};

const CATEGORY_KEYS = {
  good: "Good",
  satisfactory: "Satisfactory",
  moderate: "Moderate",
  poor: "Poor",
  "very poor": "Very Poor",
  very_poor: "Very Poor",
  verypoor: "Very Poor",
  severe: "Severe",
};

const TRANSLATION_KEYS = {
  Good: "aqi.good",
  Satisfactory: "aqi.satisfactory",
  Moderate: "aqi.moderate",
  Poor: "aqi.poor",
  "Very Poor": "aqi.veryPoor",
  Severe: "aqi.severe",
};

export function normalizeAqiCategory(category) {
  if (!category) return null;
  return CATEGORY_KEYS[String(category).trim().toLowerCase()] ?? null;
}

export function getAqiColor(category) {
  return AQI_COLORS[normalizeAqiCategory(category)] ?? "#475569";
}

export function getAqiTextColor(category) {
  const normalized = normalizeAqiCategory(category);
  // WCAG AA on #558B2F: #111827 measures 4.33:1 (fails); #000000 is 5.12:1.
  if (normalized === "Satisfactory") return "#000000";
  return ["Moderate", "Poor"].includes(normalized) ? "#111827" : "#FFFFFF";
}

export function getAqiCategoryLabel(category, t) {
  const normalized = normalizeAqiCategory(category);
  return normalized
    ? t(TRANSLATION_KEYS[normalized])
    : category || t("aqi.unknown");
}

export function getDataStatusLabel(status, t) {
  const key = String(status || "").toLowerCase();
  return t(
    ["reliable", "delayed", "incomplete", "unavailable"].includes(key)
      ? `data.${key}`
      : "data.unknown",
  );
}
