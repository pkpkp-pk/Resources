"""Shared API helpers: consistent error shape and recommendation payloads."""
from fastapi import HTTPException
from fastapi.responses import JSONResponse

from .models import GuidanceRule
from .text import rule_text


def api_error(status: int, code: str, message: str, retry_hint: str | None = None) -> HTTPException:
    return HTTPException(status_code=status,
                         detail={"code": code, "message": message, "retry_hint": retry_hint})


def error_response(status: int, detail) -> JSONResponse:
    if isinstance(detail, dict) and "code" in detail:
        body = {"error": detail}
    else:
        body = {"error": {"code": "error", "message": str(detail), "retry_hint": None}}
    return JSONResponse(status_code=status, content=body)


def recommendations_payload(matched: list[GuidanceRule], lang: str,
                            data_timestamp: str | None) -> list[dict]:
    return [{"action_code": r.action_code, **rule_text(r.text_key, lang),
             "rule_id": r.rule_id, "version": r.version, "source_citation": r.source_citation,
             "data_timestamp": data_timestamp} for r in matched]


def sources_payload(matched: list[GuidanceRule]) -> list[dict]:
    return [{"rule_id": r.rule_id, "version": r.version, "citation": r.source_citation}
            for r in matched]
