"""
API Dependencies
==================
Database connections and shared dependencies for FastAPI routes.
"""

import os
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Generator, List

from src.utils.helpers import get_project_root


def _get_db_path() -> str:
    """Resolve SQLite database path."""
    root = get_project_root()
    db_path = root / "data" / "covid_morocco.db"
    if db_path.exists():
        return str(db_path)
    # Fallback: search common locations
    for p in ["data/covid_morocco.db", "../data/covid_morocco.db"]:
        if Path(p).exists():
            return p
    raise FileNotFoundError(
        "Database not found. Run the pipeline first: python -m src.main --mode demo"
    )


def get_db() -> Generator[sqlite3.Connection, None, None]:
    """FastAPI dependency: yields a SQLite connection."""
    conn = sqlite3.connect(_get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def query_db(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Execute a query and return list of dicts."""
    cursor = conn.execute(sql, params)
    columns = [desc[0] for desc in cursor.description] if cursor.description else []
    rows = cursor.fetchall()
    return [dict(zip(columns, row)) for row in rows]


def query_one(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> Dict[str, Any]:
    """Execute a query and return a single dict (or empty dict)."""
    results = query_db(conn, sql, params)
    return results[0] if results else {}


# ─── PostgreSQL support (optional) ───────────────────────────

def get_pg_connection():
    """Get PostgreSQL connection if available (for production)."""
    try:
        import psycopg2
        import psycopg2.extras
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.getenv("DB_NAME", "covid_morocco"),
            user=os.getenv("DB_USER", "covid_user"),
            password=os.getenv("DB_PASSWORD", "covid_pass"),
        )
        conn.cursor_factory = psycopg2.extras.RealDictCursor
        return conn
    except Exception:
        return None
