import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_db_dir = tempfile.mkdtemp(prefix="smog-test-")
os.environ["SMOG_DATABASE_URL"] = f"sqlite:///{_db_dir}/test.db"
os.environ["SMOG_SCHEDULER_ENABLED"] = "false"
os.environ["SMOG_DATA_PROVIDER"] = "fixture"
os.environ["SMOG_ASSISTANT_RATE_LIMIT_PER_MINUTE"] = "1000"

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.ingestion import ingest_once
from app.main import app

Base.metadata.create_all(engine)  # tables exist before test-module collection


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        ingest_once()  # load the recorded fixture once, scheduler disabled
        yield c
