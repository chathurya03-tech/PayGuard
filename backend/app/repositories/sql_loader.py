"""Loader for parameterized SQL files in backend/app/sql/."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from sqlalchemy import TextClause, text

_SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


@lru_cache(maxsize=32)
def load_sql(filename: str) -> TextClause:
    """Load a .sql file from app/sql/ and return a SQLAlchemy TextClause."""
    path = _SQL_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"SQL file not found: {path}")
    return text(path.read_text(encoding="utf-8"))
