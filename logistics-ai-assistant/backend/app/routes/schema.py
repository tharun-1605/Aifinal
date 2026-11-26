"""Database schema and health inspection endpoints."""

from typing import Any

from fastapi import APIRouter

from app.config import get_settings
from app.database.connection import get_readonly_sqlite_connection
from app.tools.schema_tool import get_schema

router = APIRouter(prefix="/api", tags=["Schema & Health"])


@router.get("/schema")
def schema_endpoint() -> dict[str, Any]:
    """Return live tables, columns, data types, keys, and relationships."""
    return get_schema()


@router.get("/health")
def health_endpoint() -> dict[str, Any]:
    """Return backend, SQLite, and LLM configuration health status."""
    settings = get_settings()
    sqlite_ok = False
    sqlite_error = None

    try:
        with get_readonly_sqlite_connection() as conn:
            conn.execute("SELECT 1;").fetchone()
            sqlite_ok = True
    except Exception as exc:
        sqlite_error = str(exc)

    return {
        "status": "healthy" if sqlite_ok else "degraded",
        "databases": {
            "sqlite": {"connected": sqlite_ok, "error": sqlite_error},
        },
        "llm": {
            "provider": "groq",
            "model": settings.groq_model,
            "configured": bool(settings.groq_api_key),
        },
    }
