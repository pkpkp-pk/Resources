import PropTypes from "prop-types";
import { useRef, useState } from "react";
import { api } from "../api.js";
import { getDataStatusLabel } from "../aqi.js";
import { formatDateTime } from "../format.js";
import { useLanguage } from "../i18n.js";
import ScreenHeader from "../components/ScreenHeader.jsx";
import DataStatusBadge from "../components/DataStatusBadge.jsx";
import ErrorBanner from "../components/ErrorBanner.jsx";
import Icon from "../components/Icon.jsx";

function AnswerMessage({ message, language }) {
  const { t } = useLanguage();
  if (message.pending) {
    return (
      <div
        className="mr-auto flex max-w-[92%] items-center gap-3 rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 shadow-sm"
        role="status"
      >
        <span
          className="h-4 w-4 animate-spin rounded-full border-2 border-brand-200 border-t-brand-700"
          aria-hidden="true"
        />
        {t("assistant.sending")}
      </div>
    );
  }
  if (message.error) {
    return (
      <div className="mr-auto w-full max-w-2xl">
        <ErrorBanner error={message.error} />
      </div>
    );
  }

  const answer = message.answer;
  const reliable = answer.data_status?.status === "Reliable";
  const timestamp = answer.as_of || answer.data_status?.as_of;

  return (
    <article
      className="mr-auto w-full max-w-2xl rounded-2xl rounded-bl-sm border border-slate-200 bg-white p-4 shadow-sm"
      aria-label={t("assistant.saathi")}
    >
      {!reliable && (
        <div
          className="mb-3 flex items-start gap-2 rounded-lg border border-amber-400 bg-amber-50 p-3 text-sm font-semibold leading-6 text-amber-950"
          role="note"
        >
          <Icon name="alert" size={18} className="mt-1 shrink-0" />
          <span>
            {t("data.notReliable", {
              status: getDataStatusLabel(answer.data_status?.status, t),
            })}
          </span>
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-wide text-brand-700">
          {t("assistant.saathi")}
        </p>
        <span className="tag bg-slate-100 text-slate-700">
          {answer.explanation_source === "gemini"
            ? t("assistant.originGemini")
            : t("assistant.originTemplate")}
        </span>
      </div>
      <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-800">
        {answer.answer}
      </p>

      <div className="mt-4 border-t border-slate-200 pt-3">
        <h3 className="text-xs font-bold text-slate-800">
          {t("assistant.sources")}
        </h3>
        {answer.sources?.length ? (
          <ul className="mt-2 space-y-2">
            {answer.sources.map((source, index) => (
              <li
                key={`${source.rule_id}-${index}`}
                className="rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-700"
              >
                <span className="font-bold">{source.rule_id}</span>
                {source.version && (
                  <span>
                    {" "}
                    · {t("home.version")} {source.version}
                  </span>
                )}
                {source.citation && (
                  <span className="mt-0.5 block break-words">
                    {source.citation}
                  </span>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-xs text-slate-600">
            {t("assistant.noSources")}
          </p>
        )}
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <DataStatusBadge dataStatus={answer.data_status} />
        <p className="meta-text">
          {t("assistant.answerTime")}:{" "}
          {formatDateTime(timestamp, language) || t("common.notAvailable")}
        </p>
      </div>
      <p className="mt-3 text-xs leading-5 text-slate-600">
        {t("notice.notMedical")}
      </p>
    </article>
  );
}

export default function Assistant({ profile }) {
  const { language, t } = useLanguage();
  const nextId = useRef(1);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [inputError, setInputError] = useState("");

  const ask = async (rawQuestion) => {
    const cleanQuestion = rawQuestion.trim().slice(0, 1000);
    if (!cleanQuestion) {
      setInputError(t("errors.questionRequired"));
      return;
    }
    if (busy) return;
    setInputError("");
    setQuestion("");
    setBusy(true);
    const pendingId = nextId.current++;
    setMessages((current) => [
      ...current,
      { id: nextId.current++, role: "user", text: cleanQuestion },
      { id: pendingId, role: "assistant", pending: true },
    ]);

    try {
      const answer = await api.askAssistant(
        cleanQuestion,
        profile.location,
        language,
      );
      setMessages((current) =>
        current.map((message) =>
          message.id === pendingId
            ? { id: pendingId, role: "assistant", answer }
            : message,
        ),
      );
    } catch (error) {
      setMessages((current) =>
        current.map((message) =>
          message.id === pendingId
            ? { id: pendingId, role: "assistant", error }
            : message,
        ),
      );
    } finally {
      setBusy(false);
    }
  };

  const suggestions = [
    ...new Set(
      ["assistant.jogging", "assistant.joggingHindi", "assistant.windows"].map(
        (key) => t(key),
      ),
    ),
  ];

  return (
    <div className="page-shell max-w-4xl">
      <ScreenHeader
        title={t("assistant.title")}
        subtitle={t("assistant.subtitle")}
      />

      <section
        className="card space-y-4"
        aria-label={t("assistant.threadLabel")}
      >
        <div className="mr-auto max-w-2xl rounded-2xl rounded-bl-sm border border-brand-100 bg-brand-50 p-4 text-sm leading-7 text-slate-700">
          <p className="mb-1 text-xs font-bold uppercase tracking-wide text-brand-700">
            {t("assistant.saathi")}
          </p>
          {t("assistant.welcome")}
        </div>

        <div
          aria-live="polite"
          aria-relevant="additions text"
          aria-atomic="false"
          className="space-y-4"
        >
          {messages.map((message) =>
            message.role === "user" ? (
              <div
                key={message.id}
                className="ml-auto max-w-[88%] rounded-2xl rounded-br-sm bg-brand-700 px-4 py-3 text-white sm:max-w-[80%]"
              >
                <p className="text-xs font-bold text-brand-100">
                  {t("assistant.you")}
                </p>
                <p className="mt-1 whitespace-pre-wrap text-sm leading-6">
                  {message.text}
                </p>
              </div>
            ) : (
              <AnswerMessage
                key={message.id}
                message={message}
                language={language}
              />
            ),
          )}
        </div>
      </section>

      <div className="mt-5">
        <h2 className="text-sm font-bold text-slate-800">
          {t("assistant.suggested")}
        </h2>
        <div className="mt-2 flex flex-wrap gap-2">
          {suggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              className="min-h-10 rounded-full border border-brand-600 bg-white px-3 py-2 text-left text-sm font-semibold text-brand-800 hover:bg-brand-50 disabled:opacity-60"
              onClick={() => ask(suggestion)}
              disabled={busy}
            >
              {suggestion}
            </button>
          ))}
        </div>
      </div>

      <form
        className="card sticky bottom-20 z-20 mt-5 border-brand-100 shadow-lg md:bottom-4"
        onSubmit={(event) => {
          event.preventDefault();
          ask(question);
        }}
      >
        <label htmlFor="assistant-question" className="field-label">
          {t("assistant.inputLabel")}
        </label>
        <textarea
          id="assistant-question"
          className="field-input min-h-24 resize-y"
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
            setInputError("");
          }}
          placeholder={t("assistant.placeholder")}
          maxLength={1000}
          rows={3}
          disabled={busy}
        />
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <p className="meta-text" aria-live="off">
            {t("assistant.characters", { count: question.length })}
          </p>
          <button
            type="submit"
            className="btn-primary"
            disabled={busy || !question.trim()}
          >
            <Icon name="send" size={18} />
            {busy ? t("assistant.sending") : t("assistant.send")}
          </button>
        </div>
        {inputError && (
          <p className="mt-2 text-sm font-semibold text-red-800" role="alert">
            {inputError}
          </p>
        )}
      </form>
    </div>
  );
}

Assistant.propTypes = { profile: PropTypes.object.isRequired };
