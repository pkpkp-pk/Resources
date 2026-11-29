import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def test_vercel_serverless_entrypoint():
    """Import backend/api/index.py with VERCEL=1 and exercise the ASGI app."""
    stale_db = Path(tempfile.gettempdir()) / "smogsaathi.db"
    stale_db.unlink(missing_ok=True)  # fresh cold start, no aged fixture data
    env = dict(os.environ)
    env["VERCEL"] = "1"
    for key in list(env):
        if key.startswith("SMOG_"):
            del env[key]
    env["SMOG_ADMIN_TOKEN"] = "test-production-token"  # after the SMOG_ purge
    script = """
import json
import tempfile
from fastapi.testclient import TestClient
from api.index import app
from app.config import settings

assert settings.database_url == f"sqlite:///{tempfile.gettempdir()}/smogsaathi.db"
assert settings.scheduler_enabled is False

with TestClient(app) as client:
    assert client.get("/healthz").json() == {"ok": True}
    data = client.get("/v1/air/current", params={"lat": 28.6469, "lon": 77.3160}).json()
    assert data["data_status"]["status"] == "Reliable"
    assert data["reading"]["aqi"] == 345  # cold-start fixture ingest ran
    print(json.dumps({"entrypoint": "ok", "status": data["data_status"]["status"]}))
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert json.loads(result.stdout.strip().splitlines()[-1])["entrypoint"] == "ok"


def test_cron_ingest_requires_auth(client):
    assert client.get("/v1/admin/cron/ingest").status_code == 403


def test_cron_ingest_with_admin_token(client):
    response = client.get("/v1/admin/cron/ingest", headers={"X-Admin-Token": "dev-admin"})
    assert response.status_code == 200
    assert response.json() == {"ingested": True, "provider": "fixture"}


def test_cron_ingest_with_bearer_secret(client, monkeypatch):
    monkeypatch.setattr("app.routers.admin.settings.cron_secret", "test-secret")
    response = client.get("/v1/admin/cron/ingest", headers={"Authorization": "Bearer test-secret"})
    assert response.status_code == 200
    assert (
        client.get("/v1/admin/cron/ingest", headers={"Authorization": "Bearer wrong"}).status_code
        == 403
    )
