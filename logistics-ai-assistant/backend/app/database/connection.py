"""Database connection helpers for SQLite (SQLAlchemy + read-only sqlite3)."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_engine_cache: dict[str, Engine] = {}


def get_sqlite_engine(db_path: Path | None = None) -> Engine:
    """Create or return a cached SQLAlchemy Engine for SQLite with foreign keys enabled."""
    path = (db_path or get_settings().resolved_sqlite_path).resolve()
    key = str(path)
    if key not in _engine_cache:
        path.parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            f"sqlite:///{path}",
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.close()

        _engine_cache[key] = engine
    return _engine_cache[key]


def get_session_factory(db_path: Path | None = None) -> sessionmaker[Session]:
    """Return a SQLAlchemy sessionmaker bound to the SQLite engine."""
    engine = get_sqlite_engine(db_path)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@contextmanager
def get_db_session(db_path: Path | None = None) -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy Session."""
    SessionLocal = get_session_factory(db_path)
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def get_readonly_sqlite_connection(
    db_path: Path | None = None,
    timeout: float = 10.0,
) -> Generator[sqlite3.Connection, None, None]:
    """Open a strictly read-only SQLite connection using URI mode=ro and PRAGMA query_only."""
    path = (db_path or get_settings().resolved_sqlite_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"SQLite database not found at {path}")
    uri = f"file:{path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=timeout, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA query_only = ON;")
        yield conn
    finally:
        conn.close()
