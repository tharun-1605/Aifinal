"""Session-based conversational memory backed by SQLite for follow-up context."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import BASE_DIR


DEFAULT_MEMORY_DB = BASE_DIR / "agent_memory.db"


class SessionMemoryManager:
    """Persists conversation turns per session_id for follow-up query resolution."""

    def __init__(self, db_path: Path | None = None):
        self.db_path = (db_path or DEFAULT_MEMORY_DB).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_table()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_table(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    standalone_question TEXT,
                    sql_query TEXT,
                    validation_status TEXT,
                    execution_status TEXT,
                    row_count INTEGER DEFAULT 0,
                    answer TEXT NOT NULL,
                    results_preview TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_history(session_id, id);"
            )

    def add_turn(
        self,
        session_id: str,
        question: str,
        standalone_question: str,
        sql_query: str,
        validation_status: str,
        execution_status: str,
        row_count: int,
        answer: str,
        results_preview: list[dict[str, Any]] | None = None,
    ) -> None:
        """Record a completed question/answer turn in session memory."""
        preview_json = json.dumps((results_preview or [])[:10], default=str)
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_history (
                    session_id, question, standalone_question, sql_query,
                    validation_status, execution_status, row_count, answer,
                    results_preview, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    session_id,
                    question,
                    standalone_question,
                    sql_query,
                    validation_status,
                    execution_status,
                    row_count,
                    answer,
                    preview_json,
                    created_at,
                ),
            )

    def get_history(self, session_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """Retrieve chronological conversation turns for a session."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, question, standalone_question, sql_query,
                       validation_status, execution_status, row_count, answer,
                       results_preview, created_at
                FROM chat_history
                WHERE session_id = ?
                ORDER BY id ASC
                LIMIT ?;
                """,
                (session_id, limit),
            ).fetchall()

        history = []
        for r in rows:
            try:
                preview = json.loads(r["results_preview"]) if r["results_preview"] else []
            except json.JSONDecodeError:
                preview = []
            history.append(
                {
                    "id": r["id"],
                    "session_id": r["session_id"],
                    "question": r["question"],
                    "standalone_question": r["standalone_question"],
                    "sql_query": r["sql_query"],
                    "validation_status": r["validation_status"],
                    "execution_status": r["execution_status"],
                    "row_count": r["row_count"],
                    "answer": r["answer"],
                    "results_preview": preview,
                    "created_at": r["created_at"],
                }
            )
        return history

    def list_sessions(self, limit: int = 30) -> list[dict[str, Any]]:
        """List recent chat sessions with turn counts and latest question."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT session_id,
                       COUNT(*) AS turn_count,
                       MAX(created_at) AS last_activity,
                       (SELECT question FROM chat_history c2
                        WHERE c2.session_id = c1.session_id
                        ORDER BY c2.id DESC LIMIT 1) AS last_question
                FROM chat_history c1
                GROUP BY session_id
                ORDER BY last_activity DESC
                LIMIT ?;
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def clear_session(self, session_id: str) -> int:
        """Delete all turns for a session_id and return number deleted."""
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM chat_history WHERE session_id = ?;", (session_id,)
            )
            return cur.rowcount

    def build_context_summary(self, session_id: str, last_n: int = 4) -> str:
        """Format recent conversation turns for LLM context and follow-up resolution."""
        turns = self.get_history(session_id, limit=50)[-last_n:]
        if not turns:
            return ""
        lines = ["Previous conversation turns in this session:"]
        for idx, t in enumerate(turns, start=1):
            lines.append(f"Turn {idx}:")
            lines.append(f"  User Question: {t['question']}")
            if t.get("standalone_question") and t["standalone_question"] != t["question"]:
                lines.append(f"  Resolved Intent: {t['standalone_question']}")
            if t.get("sql_query"):
                lines.append(f"  SQL Used: {t['sql_query']}")
            lines.append(f"  Rows Returned: {t['row_count']}")
            lines.append(f"  Assistant Answer: {t['answer'][:400]}")
        return "\n".join(lines)


_memory_manager: SessionMemoryManager | None = None


def get_memory_manager(db_path: Path | None = None) -> SessionMemoryManager:
    """Return shared SessionMemoryManager instance."""
    global _memory_manager
    if _memory_manager is None or db_path is not None:
        _memory_manager = SessionMemoryManager(db_path=db_path)
    return _memory_manager
