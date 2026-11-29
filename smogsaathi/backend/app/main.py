import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .db import Base, SessionLocal, engine
from .errors import error_response
from .ingestion import ingest_once, start_scheduler
from .models import Reading
from .routers import admin, air, assistant, geo, insights, plan, profile
from .rules import seed_rules

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize storage and rules; own fixture loading and scheduler lifetime."""
    if os.environ.get("VERCEL") and settings.admin_token == "dev-admin":
        # NFR-008: the known development credential must never protect a
        # production deployment. Set SMOG_ADMIN_TOKEN to a strong secret.
        raise RuntimeError(
            "SMOG_ADMIN_TOKEN is still the development default; "
            "set a strong secret before deploying to production."
        )
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        seed_rules(db)
        empty = db.query(Reading).first() is None
    finally:
        db.close()
    if empty and settings.data_provider == "fixture":
        # Cold start (e.g. each new serverless instance): load the recorded
        # sample once so the demo never shows an empty database.
        ingest_once()
    scheduler = start_scheduler() if settings.scheduler_enabled else None
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="SmogSaathi API", version="1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (air, insights, assistant, profile, plan, admin, geo):
    app.include_router(module.router)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Render HTTP exceptions in the standard API error envelope."""
    return error_response(exc.status_code, exc.detail)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Render request validation failures as a 422 API error envelope."""
    return error_response(
        422,
        {
            "code": "validation_error",
            "message": str(exc.errors()),
            "retry_hint": "Fix the request body and retry.",
        },
    )


@app.get("/healthz")
def healthz() -> dict[str, bool]:
    """Return a lightweight process-liveness response."""
    return {"ok": True}
