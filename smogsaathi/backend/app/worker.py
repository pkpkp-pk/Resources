"""Standalone ingestion worker for docker-compose (SRS 3.4)."""

import time

from .db import Base, engine
from .ingestion import start_scheduler

WORKER_IDLE_SLEEP_SECONDS = 3600


def main() -> None:
    """Create tables, start the ingestion scheduler, then idle forever."""
    Base.metadata.create_all(engine)
    start_scheduler()
    while True:
        time.sleep(WORKER_IDLE_SLEEP_SECONDS)


if __name__ == "__main__":
    main()
