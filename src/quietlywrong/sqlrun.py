"""Run model-written SQL safely: read-only, SELECT only, with time and row limits."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from urllib.parse import quote

# SQLite authorizer action codes that a read-only query needs.
_SQLITE_READ = 20
_SQLITE_SELECT = 21
_SQLITE_FUNCTION = 31
_SQLITE_RECURSIVE = 33
_ALLOWED = {_SQLITE_READ, _SQLITE_SELECT, _SQLITE_FUNCTION, _SQLITE_RECURSIVE}


@dataclass
class QueryResult:
    ok: bool
    rows: list = field(default_factory=list)
    error: Optional[str] = None


def _authorizer(action, *_args):
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


def _connect(path: Path) -> sqlite3.Connection:
    uri = f"file:{quote(str(Path(path).resolve()))}?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True)
    conn.text_factory = lambda raw: raw.decode("utf-8", "replace")
    return conn


def read_schema(path: Path) -> str:
    """The CREATE TABLE statements for a database."""
    conn = _connect(path)
    try:
        rows = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    finally:
        conn.close()
    return "\n\n".join(" ".join(row[0].split()) + ";" for row in rows)


def run_query(path: Path, sql: str, timeout: float = 5.0, max_rows: int = 5000) -> QueryResult:
    if not sql or not sql.strip():
        return QueryResult(False, error="empty query")
    conn = _connect(path)
    deadline = time.monotonic() + timeout
    conn.set_authorizer(_authorizer)
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
    try:
        cursor = conn.execute(sql)
        if cursor.description is None:
            return QueryResult(False, error="not a query")
        rows = cursor.fetchmany(max_rows + 1)
        if len(rows) > max_rows:
            return QueryResult(False, error="too many rows")
        return QueryResult(True, rows=rows)
    except (sqlite3.Error, sqlite3.Warning, ValueError, OverflowError) as exc:
        return QueryResult(False, error=f"{type(exc).__name__}: {exc}")
    finally:
        conn.close()
