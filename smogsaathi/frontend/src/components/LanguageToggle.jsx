import PropTypes from "prop-types";
import { useLanguage } from "../i18n.js";

export default function LanguageToggle({ onChange, compact = false }) {
  const { language, setLanguage, t } = useLanguage();

  const choose = (next) => {
    if (next === language) return;
    setLanguage(next);
    onChange?.(next);
  };

  return (
    <div
      className="inline-flex rounded-full border border-white/25 bg-white/10 p-1"
      role="group"
      aria-label={t("common.language")}
    >
      {["en", "hi"].map((code) => (
        <button
          key={code}
          type="button"
          aria-pressed={language === code}
          onClick={() => choose(code)}
          className={`min-h-8 rounded-full px-3 text-xs font-bold transition ${
            language === code
              ? "bg-white text-brand-900 shadow-sm"
              : "text-white hover:bg-white/15"
          } ${compact ? "min-w-10" : "min-w-12"}`}
        >
          {code === "en" ? "EN" : "हिं"}
          <span className="sr-only">
            {code === "en" ? t("common.english") : t("common.hindi")}
          </span>
        </button>
      ))}
    </div>
  );
}

LanguageToggle.propTypes = {
  onChange: PropTypes.func,
  compact: PropTypes.bool,
};
