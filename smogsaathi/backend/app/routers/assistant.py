import re

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..context import (
    AirContext,
    build_air_context,
    get_user_profile,
    iso,
    rule_context,
    rule_context_snapshot,
)
from ..corpus import retrieve
from ..db import get_db
from ..errors import ensure_status_disclosure, sources_payload
from ..gemini import explain, is_medical_question, sanitise_question
from ..models import GuidanceRule, RecommendationLog
from ..ratelimit import rate_limit
from ..rules import RuleContext, active_rules, evaluate
from ..text import line, rule_text
from .insights import detected_summary, resolve_location

router = APIRouter(prefix="/v1/assistant", tags=["assistant"])

# Hindi alternatives match without \b: Devanagari combining marks are not \w.
EXERCISE = re.compile(
    r"\b(jog|jogging|run|running|exercise|workout|gym|cycle|cycling|walk)\b"
    r"|दौड़|जॉगिंग|व्यायाम|कसरत|सैर",
    re.IGNORECASE,
)

TEMPLATE_ADVICE_RULE_LIMIT = 3


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=settings.assistant_max_question_chars)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    language: str | None = Field(None, pattern="^(en|hi)$")


def medical_redirect_response(
    db: Session, client_id: str | None, question: str, language: str
) -> dict:
    """FR-034: fixed professional-care redirect, logged, with no model call."""
    answer = line("assistant.medical_redirect", language)
    db.add(
        RecommendationLog(
            user_id=client_id,
            kind="assistant",
            context_snapshot={"question": question},
            rule_ids=[],
            ai_text=answer,
            explanation_source="template",
            data_timestamps={"reading": None},
        )
    )
    db.commit()
    return {
        "answer": answer,
        "sources": [],
        "passages": [],
        "data_status": AirContext().data_status(),
        "as_of": None,
        "explanation_source": "template",
    }


def build_answer_template(air: AirContext, matched: list[GuidanceRule], language: str) -> str:
    """Deterministic fallback answer: detected summary plus top rule advice."""
    if air.status == "Unavailable":
        return rule_text("rec.data_unavailable", language)["detail"]
    detected = detected_summary(air, language)
    advice = " ".join(
        rule_text(r.text_key, language)["detail"] for r in matched[:TEMPLATE_ADVICE_RULE_LIMIT]
    )
    return f"{detected} {advice}".strip()


def build_explanation_payload(
    air: AirContext,
    question: str,
    matched: list[GuidanceRule],
    passages: list[dict],
    language: str,
    template: str,
) -> dict:
    """Assemble the only data Gemini may see: context, rules, passages, template."""
    return {
        "context": air.snapshot(),
        "question": question,
        "recommendations": [
            {"rule_id": r.rule_id, "action_code": r.action_code, **rule_text(r.text_key, language)}
            for r in matched
        ],
        "retrieved_passages": passages,
        "rule_ids": [r.rule_id for r in matched],
        "template_text": template,
    }


def log_assistant_decision(
    db: Session,
    client_id: str | None,
    question: str,
    air: AirContext,
    rc: RuleContext,
    matched: list[GuidanceRule],
    passages: list[dict],
    answer: str,
    source: str,
    observed: str | None,
) -> None:
    """FR-112: persist inputs, rule IDs, passages, answer and timestamps."""
    db.add(
        RecommendationLog(
            user_id=client_id,
            kind="assistant",
            context_snapshot={
                **air.snapshot(),
                "question": question,
                "rule_inputs": rule_context_snapshot(rc),
                "passage_ids": [p["passage_id"] for p in passages],
            },
            rule_ids=[f"{r.rule_id}@v{r.version}" for r in matched],
            ai_text=answer,
            explanation_source=source,
            data_timestamps={"reading": observed},
        )
    )
    db.commit()


def cited_sources(matched: list[GuidanceRule], cited: list[str]) -> list[dict]:
    """Filter sources to model-cited rules only when citations were returned."""
    sources = sources_payload(matched)
    if cited:
        sources = [s for s in sources if s["rule_id"] in cited]
    return sources


@router.post("/ask", dependencies=[Depends(rate_limit)])
def ask(
    body: AskRequest,
    request: Request,
    x_client_id: str | None = Header(None, alias="X-Client-Id"),
    db: Session = Depends(get_db),
) -> dict:
    """Answer an air-quality question: rules, retrieval, guarded explanation, audit."""
    user, profile = get_user_profile(db, x_client_id)
    language = body.language or (user.language if user else "en")
    question = sanitise_question(body.question)

    # Medical/emergency questions redirect before any location requirement.
    if is_medical_question(question):
        return medical_redirect_response(db, x_client_id, question, language)

    lat, lon = resolve_location(body.lat, body.lon, profile)
    air = build_air_context(db, lat, lon)
    observed = iso(air.reading.observed_at) if air.reading else None

    activities = {"outdoor_exercise"} if EXERCISE.search(question) else set()
    rc = rule_context(air, profile, activities)
    matched = evaluate(active_rules(db), rc)
    passages = retrieve(question)  # FR-033: curated passages ground the answer

    template = build_answer_template(air, matched, language)
    payload = build_explanation_payload(air, question, matched, passages, language, template)
    answer, source, cited = explain(payload, question=question, language=language)
    answer = ensure_status_disclosure(answer, air, language)

    log_assistant_decision(
        db, x_client_id, question, air, rc, matched, passages, answer, source, observed
    )
    return {
        "answer": answer,
        "sources": cited_sources(matched, cited),
        "passages": passages,
        "data_status": air.data_status(),
        "as_of": observed,
        "explanation_source": source,
    }
