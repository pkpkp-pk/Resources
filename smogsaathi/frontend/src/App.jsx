import { useCallback, useEffect, useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { api } from "./api.js";
import { useLanguage } from "./i18n.js";
import Layout from "./components/Layout.jsx";
import LoadingState from "./components/LoadingState.jsx";
import ErrorBanner from "./components/ErrorBanner.jsx";
import { profilePayload } from "./profile-utils.js";
import Onboarding from "./screens/Onboarding.jsx";
import Home from "./screens/Home.jsx";
import Assistant from "./screens/Assistant.jsx";
import Planner from "./screens/Planner.jsx";
import Settings from "./screens/Settings.jsx";

export default function App() {
  const { language, setLanguage, t } = useLanguage();
  const navigate = useNavigate();
  const [profile, setProfile] = useState(undefined);
  const [loadError, setLoadError] = useState(null);
  const [languageError, setLanguageError] = useState(null);
  const [online, setOnline] = useState(() => navigator.onLine);

  const loadProfile = useCallback(
    async (requestedLanguage = language, signal) => {
      setLoadError(null);
      try {
        const saved = await api.getProfile(requestedLanguage, signal);
        setProfile(saved);
        if (
          (saved.language === "en" || saved.language === "hi") &&
          saved.language !== requestedLanguage
        ) {
          setLanguage(saved.language);
        }
        return saved;
      } catch (error) {
        if (error.name === "AbortError") return null;
        if (error.status === 404) {
          setProfile(null);
        } else {
          setLoadError(error);
        }
        return null;
      }
    },
    [language, setLanguage],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadProfile(language, controller.signal);
    return () => controller.abort();
    // Profile is loaded once; subsequent edits explicitly refresh it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const updateOnline = () => setOnline(true);
    const updateOffline = () => setOnline(false);
    window.addEventListener("online", updateOnline);
    window.addEventListener("offline", updateOffline);
    return () => {
      window.removeEventListener("online", updateOnline);
      window.removeEventListener("offline", updateOffline);
    };
  }, []);

  const saveProfile = useCallback(async (payload) => {
    // PUT returns the canonical profile; no redundant GET round trip.
    const fresh = await api.updateProfile(payload, payload.language);
    setProfile(fresh);
    return fresh;
  }, []);

  const changeLanguage = async (next) => {
    setLanguageError(null);
    if (!profile?.consent_at || !profile.location) return;
    try {
      const payload = profilePayload(
        { ...profile, language: next },
        profile.location,
        t("onboarding.selectedLocation"),
      );
      await saveProfile(payload);
    } catch (error) {
      setLanguageError(error);
    }
  };

  const completeOnboarding = async (payload) => {
    const fresh = await saveProfile(payload);
    navigate("/", { replace: true });
    return fresh;
  };

  const finishDeletion = () => {
    localStorage.clear();
    setProfile(null);
    setLoadError(null);
    setLanguageError(null);
    navigate("/", { replace: true });
  };

  const ready = Boolean(profile?.consent_at && profile?.location);

  return (
    <Layout
      showNavigation={ready}
      onLanguageChange={changeLanguage}
      offline={!online}
      globalError={languageError}
    >
      {loadError ? (
        <div className="page-shell max-w-2xl">
          <h1 className="page-title mb-5">{t("app.name")}</h1>
          <ErrorBanner
            error={loadError}
            title={t("errors.profileLoad")}
            onRetry={() => {
              setProfile(undefined);
              loadProfile();
            }}
          />
        </div>
      ) : profile === undefined ? (
        <div className="page-shell">
          <LoadingState />
        </div>
      ) : !ready ? (
        <Onboarding initialProfile={profile} onComplete={completeOnboarding} />
      ) : (
        <Routes>
          <Route path="/" element={<Home profile={profile} />} />
          <Route path="/assistant" element={<Assistant profile={profile} />} />
          <Route path="/planner" element={<Planner profile={profile} />} />
          <Route
            path="/settings"
            element={
              <Settings
                profile={profile}
                onSave={saveProfile}
                onDeleted={finishDeletion}
              />
            }
          />
          <Route path="/onboarding" element={<Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      )}
    </Layout>
  );
}
