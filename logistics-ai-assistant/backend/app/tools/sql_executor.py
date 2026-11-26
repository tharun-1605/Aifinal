"""Safe read-only SQL execution tool for SQLite with timeout and row limits."""

import logging
import time
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.database.connection import get_readonly_sqlite_connection
from app.tools.schema_tool import get_schema
from app.tools.sql_validator import validate_sql

logger = logging.getLogger(__name__)


def _to_json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def execute_sql(
    query: str,
    db_path: Path | None = None,
    timeout_seconds: int | None = None,
    max_rows: int | None = None,
) -> dict[str, Any]:
    """
    Validate and safely execute a read-only SQL query against SQLite.

    Returns structured JSON-serializable results, column names, row count,
    execution time, validation status, and execution status.
    """
    settings = get_settings()
    timeout = timeout_seconds or settings.query_timeout_seconds
    row_limit = max_rows or settings.max_result_rows

    schema = get_schema(db_path=db_path)
    validation = validate_sql(
        query=query,
        allowed_tables=schema["allowed_tables"],
        max_rows=row_limit,
    )

    if not validation["valid"]:
        logger.warning("Blocked invalid SQL query: %s", validation["error"])
        return {
            "success": False,
            "sql_query": query,
            "validation_status": "rejected",
            "execution_status": "blocked",
            "error": validation["error"],
            "columns": [],
            "results": [],
            "row_count": 0,
            "execution_time": 0.0,
            "engine": "sqlite",
        }

    safe_sql = validation["normalized_sql"]
    start_time = time.perf_counter()

    try:
        columns, rows = _execute_sqlite(
            safe_sql, db_path=db_path, timeout=timeout, max_rows=row_limit
        )
        elapsed = round(time.perf_counter() - start_time, 4)
        logger.info("Executed SQL (sqlite) in %.4fs -> %d rows", elapsed, len(rows))
        return {
            "success": True,
            "sql_query": safe_sql,
            "validation_status": "approved",
            "execution_status": "success",
            "error": None,
            "columns": columns,
            "results": rows,
            "row_count": len(rows),
            "execution_time": elapsed,
            "engine": "sqlite",
        }

    except Exception as exc:
        elapsed = round(time.perf_counter() - start_time, 4)
        logger.error("SQL execution failed (sqlite): %s", exc)
        return {
            "success": False,
            "sql_query": safe_sql,
            "validation_status": "approved",
            "execution_status": "error",
            "error": str(exc),
            "columns": [],
            "results": [],
            "row_count": 0,
            "execution_time": elapsed,
            "engine": "sqlite",
        }


def _execute_sqlite(
    safe_sql: str,
    db_path: Path | None,
    timeout: int,
    max_rows: int,
) -> tuple[list[str], list[dict[str, Any]]]:
    with get_readonly_sqlite_connection(db_path=db_path, timeout=float(timeout)) as conn:
        deadline = time.monotonic() + timeout

        def _progress_handler() -> int:
            return 1 if time.monotonic() > deadline else 0

        conn.set_progress_handler(_progress_handler, 10000)
        try:
            cursor = conn.execute(safe_sql)
            columns = [desc[0] for desc in (cursor.description or [])]
            fetched = cursor.fetchmany(max_rows)
            rows = [
                {col: _to_json_safe(row[idx]) for idx, col in enumerate(columns)}
                for row in fetched
            ]
            return columns, rows
        finally:
            conn.set_progress_handler(None, 0)
