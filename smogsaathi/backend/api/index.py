"""ASGI entrypoint for the Vercel `backend` service (FastAPI framework).

The service root is this backend directory; /v1/* and /healthz are routed
here by the top-level rewrites with the original path preserved.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402,F401
