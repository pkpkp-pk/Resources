"""Shared API helpers: consistent error shape and recommendation payloads."""

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from .context import AirContext
from .models import GuidanceRule
from .text import line, rule_text, status_label

STATUS_DISCLOSURE_WINDOW_CHARS = 200


def api_error(status: int, code: str, message: str, retry_hint: str | None = None) -> HTTPException:
    """Build an HTTPException using the API's structured error detail."""
    return HTTPException(
        status_code=status, detail={"code": code, "message": message, "retry_hint": retry_hint}
    )


def error_response(status: int, detail: object) -> JSONResponse:
    """Convert exception detail into the standard JSON error envelope."""
    if isinstance(detail, dict) and "code" in detail:
        body = {"error": detail}
    else:
        body = {"error": {"code": "error", "message": str(detail), "retry_hint": None}}
    return JSONResponse(status_code=status, content=body)


def reason_for(rule: GuidanceRule, air: AirContext) -> str:
    """Machine-readable reason code (FR-031): what triggered this rule."""
    if rule.conditions.get("data_status"):
        return f"DATA_{rule.conditions['data_status'].upper()}"
    if air.category:
        return "AQI_" + air.category.upper().replace(" ", "_")
    return "CONTEXT"


def recommendations_payload(
    matched: list[GuidanceRule],
    lang: str,
    data_timestamp: str | None,
    air: AirContext | None = None,
) -> list[dict]:
    """Serialize matched rules as localized recommendation objects."""
    return [
        {
            "action_code": r.action_code,
            "reason_code": reason_for(r, air) if air else "CONTEXT",
            "data_source": (air.reading.source if air and air.reading else None),
            **rule_text(r.text_key, lang),
            "rule_id": r.rule_id,
            "version": r.version,
            "source_citation": r.source_citation,
            "data_timestamp": data_timestamp,
        }
        for r in matched
    ]


def sources_payload(matched: list[GuidanceRule]) -> list[dict]:
    """Serialize matched rules as citation metadata."""
    return [
        {"rule_id": r.rule_id, "version": r.version, "citation": r.source_citation} for r in matched
    ]


def ensure_status_disclosure(answer: str, air: AirContext, language: str) -> str:
    """FR-035: non-Reliable data is disclosed first, in the user's language.

    Shared by insights and assistant so neither path trusts the model's prompt
    compliance. Skipped when the answer already names the status up front.
    """
    if air.status == "Reliable":
        return answer
    if air.status.lower() in answer[:STATUS_DISCLOSURE_WINDOW_CHARS].lower():
        return answer
    prefix = line("assistant.status_prefix", language, status=status_label(air.status, language))
    return prefix + answer
