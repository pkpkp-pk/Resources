"""Standalone ingestion worker for docker-compose (SRS 3.4)."""
import time

from .db import Base, engine
from .ingestion import start_scheduler

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    start_scheduler()
    while True:
        time.sleep(3600)
