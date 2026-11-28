import re

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..aqi import LABELS
from ..config import settings
from ..context import (AirContext, build_air_context, get_user_profile, iso,
                       rule_context, rule_context_snapshot)
from ..corpus import retrieve
from ..db import get_db
from ..errors import api_error, sources_payload
from ..gemini import explain, is_medical_question, sanitise_question
from ..models import RecommendationLog
from ..ratelimit import rate_limit
from ..rules import active_rules, evaluate
from ..text import line, rule_text
from .insights import ist_time, resolve_location

router = APIRouter(prefix="/v1/assistant", tags=["assistant"])

# Hindi alternatives match without \b: Devanagari combining marks are not \w.
EXERCISE = re.compile(r"\b(jog|jogging|run|running|exercise|workout|gym|cycle|cycling|walk)\b"
                      r"|दौड़|जॉगिंग|व्यायाम|कसरत|सैर", re.IGNORECASE)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=settings.assistant_max_question_chars)
    lat: float | None = Field(None, ge=-90, le=90)
    lon: float | None = Field(None, ge=-180, le=180)
    language: str | None = Field(None, pattern="^(en|hi)$")


@router.post("/ask", dependencies=[Depends(rate_limit)])
def ask(body: AskRequest, request: Request,
        x_client_id: str | None = Header(None, alias="X-Client-Id"),
        db: Session = Depends(get_db)):
    user, profile = get_user_profile(db, x_client_id)
    language = body.language or (user.language if user else "en")
    question = sanitise_question(body.question)

    if is_medical_question(question):
        # FR-034: fixed professional-care redirect, no model call. Handled
        # before location resolution — emergencies never get location_required.
        answer = line("assistant.medical_redirect", language)
        db.add(RecommendationLog(user_id=x_client_id, kind="assistant",
                                 context_snapshot={"question": question},
                                 rule_ids=[], ai_text=answer, explanation_source="template",
                                 data_timestamps={"reading": None}))
        db.commit()
        return {"answer": answer, "sources": [], "passages": [],
                "data_status": AirContext().data_status(), "as_of": None,
                "explanation_source": "template"}

    lat, lon = resolve_location(body.lat, body.lon, profile)
    air = build_air_context(db, lat, lon)
    observed = iso(air.reading.observed_at) if air.reading else None

    activities = {"outdoor_exercise"} if EXERCISE.search(question) else set()
    rc = rule_context(air, profile, activities)
    matched = evaluate(active_rules(db), rc)
    # FR-033 / SRS 8.5: retrieved curated passages ground the answer (RAG).
    passages = retrieve(question)

    if air.status == "Unavailable":
        template = rule_text("rec.data_unavailable", language)["detail"]
    else:
        detected = line("detected.summary", language,
                        station=air.station.name, aqi=air.aqi, category=air.category,
                        pollutant=LABELS.get(air.dominant, "n/a"), time=ist_time(air.reading.observed_at))
        advice = " ".join(rule_text(r.text_key, language)["detail"] for r in matched[:3])
        template = f"{detected} {advice}".strip()
        if air.status != "Reliable":
            # FR-035: status disclosure comes first.
            template = line("assistant.status_prefix", language, status=air.status) + template

    payload = {"context": air.snapshot(), "question": question,
               "recommendations": [{"rule_id": r.rule_id, "action_code": r.action_code,
                                    **rule_text(r.text_key, language)} for r in matched],
               "retrieved_passages": passages,
               "rule_ids": [r.rule_id for r in matched], "template_text": template}
    answer, source, cited = explain(payload, question=question, language=language)
    if source == "gemini" and air.status != "Reliable":
        # Guardrail holds even if the model ignored the instruction; skip the
        # prefix when the model already disclosed the status in its own words.
        if air.status.lower() not in answer[:200].lower():
            prefix = line("assistant.status_prefix", language, status=air.status)
            answer = prefix + answer

    db.add(RecommendationLog(user_id=x_client_id, kind="assistant",
                             context_snapshot={**air.snapshot(), "question": question,
                                               "rule_inputs": rule_context_snapshot(rc),
                                               "passage_ids": [p["passage_id"] for p in passages]},
                             rule_ids=[f"{r.rule_id}@v{r.version}" for r in matched],
                             ai_text=answer, explanation_source=source,
                             data_timestamps={"reading": observed}))
    db.commit()
    sources = sources_payload(matched)
    if cited:
        sources = [s for s in sources if s["rule_id"] in cited]
    return {"answer": answer, "sources": sources, "passages": passages,
            "data_status": air.data_status(), "as_of": observed, "explanation_source": source}
