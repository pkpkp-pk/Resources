// Same origin in production (Vercel routes /v1 to the backend service;
// docker-compose nginx proxies /v1). Localhost API only during vite dev.
const BASE_URL =
  import.meta.env.VITE_API_URL ??
  (import.meta.env.DEV ? "http://localhost:8000" : "");
const CLIENT_ID_KEY = "smog_client_id";

export function getClientId() {
  let id = localStorage.getItem(CLIENT_ID_KEY);
  if (!id) {
    id =
      globalThis.crypto?.randomUUID?.() ??
      "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (character) => {
        const random = Math.floor(Math.random() * 16);
        const value = character === "x" ? random : (random & 0x3) | 0x8;
        return value.toString(16);
      });
    localStorage.setItem(CLIENT_ID_KEY, id);
  }
  return id;
}

export class ApiError extends Error {
  constructor(
    message,
    {
      code = "REQUEST_FAILED",
      retryHint = null,
      status = 0,
      network = false,
    } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.retryHint = retryHint;
    this.status = status;
    this.network = network;
  }
}

async function request(
  path,
  {
    method = "GET",
    params = {},
    body,
    language = "en",
    signal,
    responseType = "json",
  } = {},
) {
  const url = new URL(
    `${BASE_URL.replace(/\/$/, "")}${path}`,
    window.location.origin,
  );
  Object.entries({ ...params, lang: language }).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "")
      url.searchParams.set(key, String(value));
  });

  let response;
  try {
    response = await fetch(url, {
      method,
      headers: {
        Accept: "application/json",
        "X-Client-Id": getClientId(),
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("", { code: "NETWORK_ERROR", network: true });
  }

  if (!response.ok) {
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      // The fallback message is localised by ErrorBanner.
    }
    const apiError = payload?.error;
    throw new ApiError(apiError?.message || "", {
      code: apiError?.code || `HTTP_${response.status}`,
      retryHint: apiError?.retry_hint || null,
      status: response.status,
    });
  }

  if (responseType === "blob") {
    const disposition = response.headers.get("content-disposition") || "";
    const filename =
      disposition.match(/filename="?([^";]+)"?/)?.[1] ||
      "smogsaathi-export.json";
    return { blob: await response.blob(), filename };
  }
  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  getProfile: (language, signal) =>
    request("/v1/profile", { language, signal }),
  updateProfile: (profile, language, signal) =>
    request("/v1/profile", {
      method: "PUT",
      body: profile,
      language,
      signal,
    }),
  getCurrentAir: (location, language, signal) =>
    request("/v1/air/current", {
      params: { lat: location.lat, lon: location.lon },
      language,
      signal,
    }),
  getStations: (location, language, signal, radius = 20) =>
    request("/v1/air/stations", {
      params: { lat: location.lat, lon: location.lon, radius },
      language,
      signal,
    }),
  resolveArea: (query, language, signal) =>
    request("/v1/geo/resolve", {
      params: { q: query },
      language,
      signal,
    }),
  getInsights: (location, language, signal) =>
    request("/v1/insights/today", {
      params: { lat: location.lat, lon: location.lon },
      language,
      signal,
    }),
  askAssistant: (question, location, language, signal) =>
    request("/v1/assistant/ask", {
      method: "POST",
      body: { question, lat: location.lat, lon: location.lon, language },
      language,
      signal,
    }),
  getPlan: (location, language, signal) =>
    request("/v1/plan/today", {
      params: location ? { lat: location.lat, lon: location.lon } : {},
      language,
      signal,
    }),
  exportData: (language, signal) =>
    request("/v1/me/export", { language, signal, responseType: "blob" }),
  deleteAccount: (language, signal) =>
    request("/v1/me", { method: "DELETE", language, signal }),
};
