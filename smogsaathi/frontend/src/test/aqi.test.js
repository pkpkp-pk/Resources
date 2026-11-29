import { describe, expect, it } from "vitest";
import {
  getAqiCategoryLabel,
  getAqiColor,
  getAqiTextColor,
  getDataStatusLabel,
  normalizeAqiCategory,
} from "../aqi.js";
import en from "../locales/en.js";

const t = (key, variables = {}) =>
  Object.entries(variables).reduce(
    (text, [name, value]) => text.replaceAll(`{${name}}`, String(value)),
    en[key] ?? key,
  );

describe("normalizeAqiCategory", () => {
  it("normalizes spelling variants", () => {
    expect(normalizeAqiCategory("very poor")).toBe("Very Poor");
    expect(normalizeAqiCategory("very_poor")).toBe("Very Poor");
    expect(normalizeAqiCategory("verypoor")).toBe("Very Poor");
    expect(normalizeAqiCategory(" Good ")).toBe("Good");
  });

  it("returns null for unknown or empty categories", () => {
    expect(normalizeAqiCategory("bogus")).toBeNull();
    expect(normalizeAqiCategory("")).toBeNull();
    expect(normalizeAqiCategory(null)).toBeNull();
  });
});

describe("colors", () => {
  it("falls back for unknown categories", () => {
    expect(getAqiColor("bogus")).toBe("#475569");
    expect(getAqiCategoryLabel("bogus", t)).toBe("bogus");
    expect(getAqiCategoryLabel(null, t)).toBe(en["aqi.unknown"]);
  });

  it("Satisfactory uses WCAG-AA compliant black text", () => {
    expect(getAqiTextColor("Satisfactory")).toBe("#000000");
  });

  it("dark backgrounds use white text", () => {
    expect(getAqiTextColor("Severe")).toBe("#FFFFFF");
    expect(getAqiTextColor("Very Poor")).toBe("#FFFFFF");
  });
});

describe("status labels", () => {
  it("localizes all four statuses", () => {
    expect(getDataStatusLabel("Reliable", t)).toBe(en["data.reliable"]);
    expect(getDataStatusLabel("Delayed", t)).toBe(en["data.delayed"]);
    expect(getDataStatusLabel("Incomplete", t)).toBe(en["data.incomplete"]);
    expect(getDataStatusLabel("Unavailable", t)).toBe(en["data.unavailable"]);
  });

  it("unknown status falls back", () => {
    expect(getDataStatusLabel("weird", t)).toBe(en["data.unknown"]);
    expect(getDataStatusLabel(null, t)).toBe(en["data.unknown"]);
  });
});
