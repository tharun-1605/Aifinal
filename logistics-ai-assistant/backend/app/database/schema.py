"""Database schema initialization for SQLite from schema.sql and ORM."""

from pathlib import Path

from app.config import get_settings
from app.database.connection import get_sqlite_engine
from app.database.models import Base

SCHEMA_SQL_PATH = Path(__file__).resolve().parent / "schema.sql"


def init_sqlite_schema(db_path: Path | None = None, sql_file: Path | None = None) -> Path:
    """Create all tables in SQLite with foreign keys enabled."""
    target_path = (db_path or get_settings().resolved_sqlite_path).resolve()
    engine = get_sqlite_engine(target_path)
    ddl_path = sql_file or SCHEMA_SQL_PATH
    if ddl_path.exists():
        raw_conn = engine.raw_connection()
        try:
            raw_conn.execute("PRAGMA foreign_keys = ON;")
            raw_conn.executescript(ddl_path.read_text(encoding="utf-8"))
            raw_conn.commit()
        finally:
            raw_conn.close()
    else:
        Base.metadata.create_all(bind=engine)
    return target_path


def init_databases(
    sqlite_path: Path | None = None,
    sql_file: Path | None = None,
) -> Path:
    """Initialize the SQLite database schema."""
    return init_sqlite_schema(sqlite_path, sql_file)
