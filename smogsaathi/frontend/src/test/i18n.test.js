import { describe, expect, it } from "vitest";
import en from "../locales/en.js";
import hi from "../locales/hi.js";

describe("locale dictionaries", () => {
  it("have identical key sets", () => {
    expect(Object.keys(hi).sort()).toEqual(Object.keys(en).sort());
  });

  it("every translation is a nonempty string", () => {
    for (const dict of [en, hi]) {
      for (const [key, value] of Object.entries(dict)) {
        expect(typeof value, key).toBe("string");
        expect(value.trim().length, key).toBeGreaterThan(0);
      }
    }
  });

  it("interpolation placeholders match per key", () => {
    const placeholders = (text) =>
      [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
    for (const key of Object.keys(en)) {
      expect(placeholders(hi[key]), key).toEqual(placeholders(en[key]));
    }
  });
});
