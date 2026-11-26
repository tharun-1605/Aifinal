"""LangGraph-orchestrated AI SQL Agent for dynamic natural-language querying."""

import logging
import re
from pathlib import Path
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.memory import SessionMemoryManager, get_memory_manager
from app.agents.sql_generator import (
    generate_conversational_reply,
    generate_sql,
    get_groq_llm,
    is_conversational_greeting,
    resolve_followup_question,
)
from app.tools.relationship_tool import get_relationships
from app.tools.result_explainer import explain_results
from app.tools.schema_tool import get_schema
from app.tools.sql_executor import execute_sql
from app.tools.sql_validator import validate_sql

logger = logging.getLogger(__name__)

DESTRUCTIVE_INTENT_RE = re.compile(
    r"\b(drop\s+table|delete\s+from|truncate\s+table|alter\s+table|insert\s+into|update\s+\w+\s+set)\b",
    re.IGNORECASE,
)


class AgentState(TypedDict, total=False):
    session_id: str
    question: str
    standalone_question: str
    db_path: str | None
    schema_text: str
    allowed_tables: list[str]
    relationship_summary: str
    conversation_context: str
    sql_query: str
    validation_status: str
    validation_error: str | None
    execution_status: str
    execution_error: str | None
    columns: list[str]
    results: list[dict[str, Any]]
    row_count: int
    execution_time: float
    answer: str
    retry_count: int
    success: bool


class LogisticsSQLAgent:
    """Stateful LangGraph SQL Agent with dynamic schema discovery, AST validation, and memory."""

    def __init__(
        self,
        llm: Any | None = None,
        memory_manager: SessionMemoryManager | None = None,
        db_path: Path | None = None,
    ):
        self._llm = llm
        self.memory = memory_manager or get_memory_manager()
        self.default_db_path = db_path
        self.checkpointer = MemorySaver()
        self.graph = self._build_graph()

    @property
    def llm(self) -> Any:
        if self._llm is None:
            self._llm = get_groq_llm(temperature=0.0)
        return self._llm

    def _build_graph(self):
        builder = StateGraph(AgentState)

        builder.add_node("discover_schema", self._node_discover_schema)
        builder.add_node("manage_memory", self._node_manage_memory)
        builder.add_node("conversational_reply", self._node_conversational_reply)
        builder.add_node("generate_sql", self._node_generate_sql)
        builder.add_node("validate_sql", self._node_validate_sql)
        builder.add_node("execute_sql", self._node_execute_sql)
        builder.add_node("explain_results", self._node_explain_results)

        builder.add_edge(START, "discover_schema")
        builder.add_edge("discover_schema", "manage_memory")
        builder.add_conditional_edges(
            "manage_memory",
            self._route_after_memory,
            {
                "greeting": "conversational_reply",
                "sql": "generate_sql",
            },
        )
        builder.add_edge("conversational_reply", END)
        builder.add_edge("generate_sql", "validate_sql")

        builder.add_conditional_edges(
            "validate_sql",
            self._route_after_validation,
            {
                "execute": "execute_sql",
                "retry": "generate_sql",
                "explain": "explain_results",
            },
        )
        builder.add_conditional_edges(
            "execute_sql",
            self._route_after_execution,
            {
                "retry": "generate_sql",
                "explain": "explain_results",
            },
        )
        builder.add_edge("explain_results", END)

        return builder.compile(checkpointer=self.checkpointer)

    def _node_discover_schema(self, state: AgentState) -> dict[str, Any]:
        db_p = Path(state["db_path"]) if state.get("db_path") else self.default_db_path
        schema = get_schema(db_path=db_p)
        rels = get_relationships(db_path=db_p)
        return {
            "schema_text": schema["schema_text"],
            "allowed_tables": schema["allowed_tables"],
            "relationship_summary": rels["relationship_summary"],
        }

    def _node_manage_memory(self, state: AgentState) -> dict[str, Any]:
        session_id = state["session_id"]
        question = state["question"]
        context = self.memory.build_context_summary(session_id)
        if is_conversational_greeting(question):
            return {
                "conversation_context": context,
                "standalone_question": question,
                "retry_count": 0,
            }
        standalone = resolve_followup_question(
            question=question,
            conversation_context=context,
            llm=self.llm,
        )
        return {
            "conversation_context": context,
            "standalone_question": standalone,
            "retry_count": 0,
        }

    def _route_after_memory(self, state: AgentState) -> str:
        if is_conversational_greeting(state.get("question", "")):
            return "greeting"
        return "sql"

    def _node_conversational_reply(self, state: AgentState) -> dict[str, Any]:
        question = state["question"]
        try:
            answer = generate_conversational_reply(
                question=question,
                schema_text=state.get("schema_text", ""),
                conversation_context=state.get("conversation_context", ""),
                llm=self.llm,
            )
            success = True
            exec_status = "conversational"
            err = None
        except Exception as exc:
            logger.error("Conversational reply failed: %s", exc)
            answer = f"I encountered an error while generating a reply: {exc}"
            success = False
            exec_status = "error"
            err = str(exc)

        self.memory.add_turn(
            session_id=state["session_id"],
            question=question,
            standalone_question=question,
            sql_query="",
            validation_status="not_required",
            execution_status=exec_status,
            row_count=0,
            answer=answer,
            results_preview=[],
        )

        return {
            "sql_query": "",
            "validation_status": "not_required",
            "execution_status": exec_status,
            "execution_error": err,
            "columns": [],
            "results": [],
            "row_count": 0,
            "execution_time": 0.0,
            "answer": answer,
            "success": success,
        }

    def _node_generate_sql(self, state: AgentState) -> dict[str, Any]:
        question = state.get("standalone_question") or state["question"]
        # If the user explicitly asks to mutate/destroy data, reject cleanly before/at validator
        if DESTRUCTIVE_INTENT_RE.search(state["question"]):
            return {
                "sql_query": state["question"].strip(),
                "retry_count": state.get("retry_count", 0) + 1,
            }

        prev_err = state.get("validation_error") or state.get("execution_error") or ""
        try:
            sql = generate_sql(
                question=question,
                schema_text=state["schema_text"],
                relationship_summary=state["relationship_summary"],
                conversation_context=state.get("conversation_context", ""),
                previous_error=prev_err,
                llm=self.llm,
            )
            return {
                "sql_query": sql,
                "validation_error": None,
                "execution_error": None,
                "retry_count": state.get("retry_count", 0) + 1,
            }
        except Exception as exc:
            logger.error("SQL generation failed: %s", exc)
            return {
                "sql_query": "",
                "validation_status": "rejected",
                "validation_error": f"LLM SQL generation error: {exc}",
                "execution_status": "blocked",
                "execution_error": str(exc),
                "retry_count": 99,  # Do not loop on LLM outage / auth failure
            }

    def _node_validate_sql(self, state: AgentState) -> dict[str, Any]:
        if state.get("validation_error") and not state.get("sql_query"):
            return {
                "validation_status": "rejected",
                "execution_status": "blocked",
            }
        result = validate_sql(
            query=state.get("sql_query", ""),
            allowed_tables=state.get("allowed_tables"),
        )
        if result["valid"]:
            return {
                "sql_query": result["normalized_sql"],
                "validation_status": "approved",
                "validation_error": None,
            }
        return {
            "validation_status": "rejected",
            "validation_error": result["error"],
            "execution_status": "blocked",
            "execution_error": result["error"],
            "columns": [],
            "results": [],
            "row_count": 0,
            "execution_time": 0.0,
        }

    def _route_after_validation(self, state: AgentState) -> str:
        if state.get("validation_status") == "approved":
            return "execute"
        if DESTRUCTIVE_INTENT_RE.search(state.get("question", "")):
            return "explain"
        if state.get("retry_count", 0) < 2 and state.get("sql_query"):
            return "retry"
        return "explain"

    def _node_execute_sql(self, state: AgentState) -> dict[str, Any]:
        db_p = Path(state["db_path"]) if state.get("db_path") else self.default_db_path
        exec_res = execute_sql(
            query=state["sql_query"],
            db_path=db_p,
        )
        return {
            "sql_query": exec_res["sql_query"],
            "validation_status": exec_res["validation_status"],
            "execution_status": exec_res["execution_status"],
            "execution_error": exec_res["error"],
            "columns": exec_res["columns"],
            "results": exec_res["results"],
            "row_count": exec_res["row_count"],
            "execution_time": exec_res["execution_time"],
        }

    def _route_after_execution(self, state: AgentState) -> str:
        if state.get("execution_status") == "success":
            return "explain"
        if state.get("retry_count", 0) < 2:
            return "retry"
        return "explain"

    def _node_explain_results(self, state: AgentState) -> dict[str, Any]:
        exec_status = state.get("execution_status", "error")
        err = state.get("execution_error") or state.get("validation_error")
        results = state.get("results", [])
        row_count = state.get("row_count", 0)
        question = state.get("standalone_question") or state["question"]

        answer = explain_results(
            question=question,
            sql_query=state.get("sql_query", ""),
            results=results,
            row_count=row_count,
            execution_status=exec_status,
            error=err,
            llm=self.llm if exec_status == "success" else None,
        )

        success = (
            state.get("validation_status") == "approved"
            and exec_status == "success"
        )

        # Save turn to persistent session memory
        self.memory.add_turn(
            session_id=state["session_id"],
            question=state["question"],
            standalone_question=question,
            sql_query=state.get("sql_query", ""),
            validation_status=state.get("validation_status", "rejected"),
            execution_status=exec_status,
            row_count=row_count,
            answer=answer,
            results_preview=results[:10],
        )

        return {
            "answer": answer,
            "success": success,
        }

    def ask(
        self,
        session_id: str,
        message: str,
        db_path: Path | None = None,
    ) -> dict[str, Any]:
        """Run the full AI SQL Agent workflow for a user question."""
        initial_state: AgentState = {
            "session_id": session_id,
            "question": message.strip(),
            "db_path": str(db_path) if db_path else (str(self.default_db_path) if self.default_db_path else None),
        }
        final_state = self.graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": session_id}},
        )

        return {
            "success": bool(final_state.get("success", False)),
            "session_id": session_id,
            "question": message.strip(),
            "standalone_question": final_state.get("standalone_question", message.strip()),
            "sql_query": final_state.get("sql_query", ""),
            "validation_status": final_state.get("validation_status", "rejected"),
            "execution_status": final_state.get("execution_status", "error"),
            "error": final_state.get("execution_error") or final_state.get("validation_error"),
            "row_count": final_state.get("row_count", 0),
            "execution_time": final_state.get("execution_time", 0.0),
            "columns": final_state.get("columns", []),
            "results": final_state.get("results", []),
            "answer": final_state.get("answer", ""),
        }


_agent_instance: LogisticsSQLAgent | None = None


def get_logistics_agent() -> LogisticsSQLAgent:
    """Return singleton LogisticsSQLAgent instance."""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = LogisticsSQLAgent()
    return _agent_instance
