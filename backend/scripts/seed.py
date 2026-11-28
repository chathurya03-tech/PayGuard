"""CLI entrypoint to seed the LedgerPilot PostgreSQL database."""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure backend/ is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import get_session_factory, init_db
from app.seed.seed_data import seed_database


def main() -> None:
    init_db()
    factory = get_session_factory()
    with factory() as db:
        result = seed_database(db)
    print(f"Seed result: {result}")


if __name__ == "__main__":
    main()
