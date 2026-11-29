import PropTypes from "prop-types";
import { NavLink } from "react-router-dom";
import { useLanguage } from "../i18n.js";
import Icon from "./Icon.jsx";
import LanguageToggle from "./LanguageToggle.jsx";
import ErrorBanner from "./ErrorBanner.jsx";

const navItems = [
  { to: "/", key: "nav.home", icon: "home", end: true },
  { to: "/assistant", key: "nav.assistant", icon: "chat" },
  { to: "/planner", key: "nav.planner", icon: "calendar" },
  { to: "/settings", key: "nav.settings", icon: "settings" },
];

function Navigation({ mobile = false }) {
  const { t } = useLanguage();
  return (
    <nav
      aria-label={t("nav.primary")}
      className={
        mobile
          ? "mobile-nav fixed inset-x-0 bottom-0 z-40 border-t border-white/70 bg-white/90 px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-2 backdrop-blur md:hidden"
          : "hidden items-center gap-1 md:flex"
      }
    >
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            mobile
              ? `flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-[11px] font-bold ${isActive ? "bg-brand-50 text-brand-800" : "text-slate-600 hover:bg-slate-50"}`
              : `flex min-h-10 items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold ${isActive ? "bg-white/15 text-white" : "text-brand-100 hover:bg-white/10 hover:text-white"}`
          }
        >
          <Icon name={item.icon} size={mobile ? 21 : 18} />
          <span>{t(item.key)}</span>
        </NavLink>
      ))}
    </nav>
  );
}

export default function Layout({
  children,
  showNavigation = true,
  onLanguageChange,
  offline = false,
  globalError,
}) {
  const { t } = useLanguage();
  return (
    <div className="min-h-screen">
      <div className="ambient-canvas" aria-hidden="true">
        <span className="ambient-glow ambient-glow--north" />
        <span className="ambient-glow ambient-glow--east" />
        <span className="ambient-orbit ambient-orbit--one" />
        <span className="ambient-orbit ambient-orbit--two" />
        <span className="ambient-orbit ambient-orbit--three" />
        <span className="ambient-speck ambient-speck--one" />
        <span className="ambient-speck ambient-speck--two" />
        <span className="ambient-speck ambient-speck--three" />
        <span className="ambient-speck ambient-speck--four" />
        <span className="ambient-breeze ambient-breeze--one" />
        <span className="ambient-breeze ambient-breeze--two" />
        <span className="ambient-breeze ambient-breeze--three" />
      </div>
      <a
        href="#main-content"
        className="fixed left-3 top-3 z-50 -translate-y-24 rounded-lg bg-white px-4 py-2 font-bold text-brand-900 shadow-lg focus:translate-y-0"
      >
        {t("common.skip")}
      </a>
      <header className="app-header sticky top-0 z-30 border-b border-white/10 text-white">
        <div className="mx-auto flex min-h-16 max-w-6xl items-center justify-between gap-3 px-4 py-2 sm:px-6">
          <NavLink
            to="/"
            className="flex min-w-0 items-center gap-2.5 rounded-lg"
            aria-label={t("app.name")}
          >
            <span className="brand-mark flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-100 text-brand-800">
              <Icon name="leaf" size={25} strokeWidth={2} />
            </span>
            <span className="min-w-0">
              <span className="block truncate text-lg font-extrabold tracking-tight">
                {t("app.name")}
              </span>
              <span className="hidden text-xs text-brand-100 lg:block">
                {t("app.tagline")}
              </span>
            </span>
          </NavLink>
          {showNavigation && <Navigation />}
          <LanguageToggle onChange={onLanguageChange} compact />
        </div>
      </header>
      {offline && (
        <div
          className="border-b border-amber-500 bg-amber-100 px-4 py-2.5 text-center text-sm font-semibold text-amber-950"
          role="status"
        >
          {t("common.offline")}
        </div>
      )}
      {globalError && (
        <div className="mx-auto max-w-6xl px-4 pt-4 sm:px-6">
          <ErrorBanner error={globalError} />
        </div>
      )}
      <main id="main-content" tabIndex={-1}>
        {children}
      </main>
      {showNavigation && <Navigation mobile />}
    </div>
  );
}

Layout.propTypes = {
  children: PropTypes.node,
  showNavigation: PropTypes.bool,
  onLanguageChange: PropTypes.func,
  offline: PropTypes.bool,
  globalError: PropTypes.object,
};
