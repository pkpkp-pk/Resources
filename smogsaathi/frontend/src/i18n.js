import en from "./locales/en.js";
import hi from "./locales/hi.js";
import {
  createContext,
  createElement,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

const dictionaries = { en, hi };

const LanguageContext = createContext(null);

function translate(language, key, variables = {}) {
  const template = dictionaries[language]?.[key] ?? dictionaries.en[key] ?? key;
  return Object.entries(variables).reduce(
    (text, [name, value]) => text.replaceAll(`{${name}}`, String(value)),
    template,
  );
}

export function LanguageProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    const saved = localStorage.getItem("smog_language");
    if (saved === "en" || saved === "hi") return saved;
    return navigator.language?.toLowerCase().startsWith("hi") ? "hi" : "en";
  });

  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem("smog_language", language);
  }, [language]);

  const setLanguage = useCallback((next) => {
    if (next === "en" || next === "hi") setLanguageState(next);
  }, []);

  const t = useCallback(
    (key, variables) => translate(language, key, variables),
    [language],
  );
  const value = useMemo(
    () => ({ language, setLanguage, t }),
    [language, setLanguage, t],
  );

  return createElement(LanguageContext.Provider, { value }, children);
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context)
    throw new Error("useLanguage must be used inside LanguageProvider");
  return context;
}

export { dictionaries };
