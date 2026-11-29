import PropTypes from "prop-types";
import { useLanguage } from "../i18n.js";
import Icon from "./Icon.jsx";

export default function ConsentDetails({ showNote = true }) {
  const { t } = useLanguage();
  const items = [
    "onboarding.consentLocation",
    "onboarding.consentRoutine",
    "onboarding.consentPurifier",
    "onboarding.consentSensitivity",
    "onboarding.consentLanguage",
    "onboarding.consentHistory",
  ];

  return (
    <div>
      <p className="text-sm leading-6 text-slate-700">
        {t("onboarding.consentIntro")}
      </p>
      <ul className="mt-3 space-y-2.5">
        {items.map((key) => (
          <li
            key={key}
            className="flex items-start gap-2.5 text-sm leading-6 text-slate-700"
          >
            <Icon
              name="check"
              size={17}
              className="mt-1 shrink-0 text-brand-700"
            />
            <span>{t(key)}</span>
          </li>
        ))}
      </ul>
      {showNote && (
        <p className="mt-4 text-sm leading-6 text-slate-600">
          {t("onboarding.consentNote")}
        </p>
      )}
    </div>
  );
}

ConsentDetails.propTypes = { showNote: PropTypes.bool };
