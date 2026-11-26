"""Chat and conversation history endpoints."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.logistics_agent import get_logistics_agent
from app.agents.memory import get_memory_manager

router = APIRouter(prefix="/api", tags=["AI SQL Agent"])


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=120)
    message: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    success: bool
    session_id: str
    question: str
    standalone_question: str
    sql_query: str
    validation_status: str
    execution_status: str
    error: str | None = None
    row_count: int
    execution_time: float
    columns: list[str]
    results: list[dict[str, Any]]
    answer: str


@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest) -> ChatResponse:
    """Process a natural-language logistics question through the AI SQL Agent."""
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be blank.")

    agent = get_logistics_agent()
    try:
        result = agent.ask(
            session_id=payload.session_id.strip(),
            message=payload.message.strip(),
        )
        return ChatResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}") from exc


@router.get("/history/{session_id}")
def get_session_history(session_id: str) -> dict[str, Any]:
    """Retrieve stored conversation history for a session."""
    memory = get_memory_manager()
    turns = memory.get_history(session_id)
    return {
        "session_id": session_id,
        "count": len(turns),
        "history": turns,
    }


@router.delete("/history/{session_id}")
def clear_session_history(session_id: str) -> dict[str, Any]:
    """Clear stored conversation history for a session."""
    memory = get_memory_manager()
    deleted = memory.clear_session(session_id)
    return {"session_id": session_id, "deleted": deleted}
