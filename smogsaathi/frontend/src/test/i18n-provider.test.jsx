import { beforeEach, describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { LanguageProvider, useLanguage } from "../i18n.js";

function Probe() {
  const { language, setLanguage, t } = useLanguage();
  return (
    <div>
      <span data-testid="language">{language}</span>
      <span data-testid="translated">{t("app.name")}</span>
      <span data-testid="fallback">{t("nonexistent.key")}</span>
      <button onClick={() => setLanguage("hi")}>to-hi</button>
      <button onClick={() => setLanguage("fr")}>to-fr</button>
    </div>
  );
}

function renderProbe() {
  return render(
    <LanguageProvider>
      <Probe />
    </LanguageProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  document.documentElement.lang = "";
});

describe("LanguageProvider", () => {
  it("saved Hindi wins over browser language", () => {
    localStorage.setItem("smog_language", "hi");
    renderProbe();
    expect(screen.getByTestId("language").textContent).toBe("hi");
  });

  it("defaults to English with no saved value and non-Hindi browser", () => {
    renderProbe();
    expect(screen.getByTestId("language").textContent).toBe("en");
  });

  it("setLanguage persists and updates the document lang attribute", async () => {
    renderProbe();
    await userEvent.click(screen.getByText("to-hi"));
    expect(screen.getByTestId("language").textContent).toBe("hi");
    expect(localStorage.getItem("smog_language")).toBe("hi");
    expect(document.documentElement.lang).toBe("hi");
  });

  it("invalid language values are ignored", async () => {
    renderProbe();
    await userEvent.click(screen.getByText("to-fr"));
    expect(screen.getByTestId("language").textContent).toBe("en");
  });

  it("unknown keys fall back to the key itself", () => {
    renderProbe();
    expect(screen.getByTestId("fallback").textContent).toBe("nonexistent.key");
  });
});
