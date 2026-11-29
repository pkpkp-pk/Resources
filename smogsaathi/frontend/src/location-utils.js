// Shared location presets and validators (no component exports here).

export const CITY_PRESETS = [
  { key: "delhi", label: "Delhi", lat: 28.6139, lon: 77.209 },
  { key: "gurugram", label: "Gurugram", lat: 28.4595, lon: 77.0266 },
  { key: "noida", label: "Noida", lat: 28.5355, lon: 77.391 },
];

export function isValidLocation(location) {
  if (
    !location ||
    location.lat === "" ||
    location.lon === "" ||
    location.lat === null ||
    location.lon === null
  )
    return false;
  const lat = Number(location.lat);
  const lon = Number(location.lon);
  return (
    Number.isFinite(lat) &&
    Number.isFinite(lon) &&
    lat >= -90 &&
    lat <= 90 &&
    lon >= -180 &&
    lon <= 180
  );
}
