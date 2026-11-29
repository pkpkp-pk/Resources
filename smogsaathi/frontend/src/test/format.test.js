import { describe, expect, it } from "vitest";
import {
  formatAge,
  formatDateTime,
  formatNumber,
  formatTime,
} from "../format.js";
import en from "../locales/en.js";

const t = (key, variables = {}) =>
  Object.entries(variables).reduce(
    (text, [name, value]) => text.replaceAll(`{${name}}`, String(value)),
    en[key] ?? key,
  );

describe("formatDateTime / formatTime", () => {
  it("null and undefined return null", () => {
    expect(formatDateTime(null, "en")).toBeNull();
    expect(formatTime(undefined, "en")).toBeNull();
  });

  it("invalid input returns the raw string", () => {
    expect(formatDateTime("not-a-date", "en")).toBe("not-a-date");
  });

  it("formats a fixed UTC instant in IST", () => {
    // 2026-11-29T00:00:00Z is 05:30 IST the same day.
    expect(formatTime("2026-11-29T00:00:00Z", "en")).toBe("05:30 am");
    expect(formatDateTime("2026-11-29T00:00:00Z", "en")).toContain("2026");
  });
});

describe("formatNumber", () => {
  it("handles null, empty, numeric strings and nonfinite values", () => {
    expect(formatNumber(null, "en")).toBeNull();
    expect(formatNumber("", "en")).toBeNull();
    expect(formatNumber("12.34", "en")).toBe("12.3");
    expect(formatNumber(Infinity, "en")).toBe("Infinity");
  });

  it("respects fraction-digit options", () => {
    expect(formatNumber(12.345, "en", 2)).toBe("12.35");
  });
});

describe("formatAge", () => {
  it("covers freshness boundaries", () => {
    expect(formatAge(null, t)).toBeNull();
    expect(formatAge(-5, t)).toBe(en["data.freshNow"]);
    expect(formatAge(0, t)).toBe(en["data.freshNow"]);
    expect(formatAge(1, t)).toBe("1 min old");
    expect(formatAge(59, t)).toBe("59 min old");
    expect(formatAge(60, t)).toBe("1 hr old");
    expect(formatAge(61, t)).toBe("1 hr 1 min old");
  });

  it("multi-day ages use days, not giant hour counts", () => {
    expect(formatAge(35755 * 60, t)).toBe("1489 days old");
    expect(formatAge(49 * 60, t)).toBe("2 days old");
  });
});
