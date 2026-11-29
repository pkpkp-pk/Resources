import { beforeEach, describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import ErrorBanner from "../components/ErrorBanner.jsx";
import { LanguageProvider } from "../i18n.js";
import en from "../locales/en.js";
import hi from "../locales/hi.js";

function renderBanner(error) {
  return render(
    <LanguageProvider>
      <ErrorBanner error={error} />
    </LanguageProvider>,
  );
}

beforeEach(() => localStorage.clear());

describe("ErrorBanner", () => {
  it("renders nothing without an error", () => {
    const { container } = renderBanner(null);
    expect(container).toBeEmptyDOMElement();
  });

  it("network errors use the localized network message", () => {
    renderBanner({ network: true });
    expect(screen.getByText(en["errors.network"])).toBeInTheDocument();
  });

  it("known API codes are localized, not raw server text", () => {
    renderBanner({
      code: "routine_required",
      message: "Save a routine in Settings...",
    });
    expect(
      screen.getByText(en["errors.api.routine_required"]),
    ).toBeInTheDocument();
  });

  it("Hindi users get Hindi for known codes", () => {
    localStorage.setItem("smog_language", "hi");
    renderBanner({ code: "location_required", message: "Provide lat/lon..." });
    expect(
      screen.getByText(hi["errors.api.location_required"]),
    ).toBeInTheDocument();
  });

  it("Hindi users get a localized generic message for unknown codes", () => {
    localStorage.setItem("smog_language", "hi");
    renderBanner({
      code: "some_new_error",
      message: "Raw English server text",
    });
    expect(screen.getByText(hi["errors.generic"])).toBeInTheDocument();
    expect(
      screen.queryByText("Raw English server text"),
    ).not.toBeInTheDocument();
  });

  it("English users still see unknown server messages", () => {
    renderBanner({
      code: "some_new_error",
      message: "Raw English server text",
    });
    expect(screen.getByText("Raw English server text")).toBeInTheDocument();
  });
});
