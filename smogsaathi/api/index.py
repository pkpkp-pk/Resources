"""Vercel serverless entrypoint: exposes the FastAPI app as one ASGI function.

Vercel's Python runtime serves `app` directly; vercel.json rewrites /v1/* and
/healthz here. The original request path is preserved, so backend routes work
unchanged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # noqa: E402,F401
