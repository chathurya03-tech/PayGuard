"""CLI entrypoint: python -m app.seed [--reset] [--perf N]."""
from __future__ import annotations

import argparse

from app.db import get_session_factory, init_db
from app.seed.data import reset_database, seed_database, seed_perf


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed LedgerPilot PostgreSQL database")
    parser.add_argument("--reset", action="store_true", help="Truncate all tables before seeding (non-prod only)")
    parser.add_argument("--perf", type=int, default=0, help="Generate N synthetic invoices for EXPLAIN ANALYZE")
    args = parser.parse_args()

    init_db()
    factory = get_session_factory()
    with factory() as db:
        if args.reset:
            reset_database(db)
        res = seed_database(db)
        print(f"Seed: {res}")
        if args.perf > 0:
            perf_res = seed_perf(db, args.perf)
            print(f"Perf seed: {perf_res}")


if __name__ == "__main__":
    main()
