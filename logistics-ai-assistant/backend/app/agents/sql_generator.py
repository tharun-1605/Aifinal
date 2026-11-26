"""LLM-based dynamic SQL generation and follow-up question resolution using Groq."""

import logging
import re
from datetime import datetime
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.config import get_settings

logger = logging.getLogger(__name__)

GREETING_OR_SMALLTALK_RE = re.compile(
    r"^\s*(?:"
    r"hi+|hello+|hey+|hii+|hola|namaste|"
    r"good\s+(?:morning|afternoon|evening|night)|"
    r"how\s+are\s+you(?:\s+doing)?|what'?s\s+up|sup|"
    r"thanks?(?:\s+you)?|thank\s+you(?:\s+so\s+much)?|"
    r"bye|goodbye|see\s+you|"
    r"who\s+are\s+you|what\s+are\s+you|what\s+can\s+you\s+do|help(?:\s+me)?"
    r")(?:\s+(?:logiai|assistant|bot|ai|there))?[!?.]*\s*$",
    re.IGNORECASE,
)


def is_conversational_greeting(message: str) -> bool:
    """Return True when the message is a standalone greeting or capability/small-talk prompt."""
    return bool(GREETING_OR_SMALLTALK_RE.match(message or ""))


def generate_conversational_reply(
    question: str,
    schema_text: str,
    conversation_context: str = "",
    llm: Any | None = None,
) -> str:
    """Generate a friendly, helpful greeting/conversational reply directly from the Groq LLM."""
    client = llm or get_groq_llm(temperature=0.4)
    system_prompt = (
        "You are LogiAI, a friendly and knowledgeable AI-powered Logistics SQL Assistant.\n"
        "The user sent a greeting, small talk, or general question about your capabilities.\n"
        "Respond warmly and concisely in natural Markdown. Briefly mention that you can answer "
        "plain-English questions by dynamically querying the live logistics database, and suggest "
        "2-3 concrete example questions relevant to the available tables.\n"
        "Do NOT output raw SQL code blocks unless the user asked for SQL."
    )
    prompt_parts = [f"AVAILABLE DATABASE SCHEMA SUMMARY:\n{schema_text}"]
    if conversation_context.strip():
        prompt_parts.append(f"CONVERSATION CONTEXT:\n{conversation_context}")
    prompt_parts.append(f"USER MESSAGE:\n{question}")

    response = client.invoke(
        [SystemMessage(content=system_prompt), HumanMessage(content="\n\n".join(prompt_parts))]
    )
    content = getattr(response, "content", "")
    cleaned = re.sub(r"<think>.*?</think>", "", str(content), flags=re.DOTALL | re.IGNORECASE).strip()
    return cleaned or "Hello! I am LogiAI. Ask me any question about customers, orders, shipments, delivery partners, or tracking."


def get_groq_llm(temperature: float = 0.0) -> ChatGroq:
    """Create a ChatGroq client configured from environment variables."""
    settings = get_settings()
    if not settings.groq_api_key:
        raise ValueError(
            "GROQ_API_KEY is not configured. Please set it in backend/.env."
        )
    return ChatGroq(
        api_key=settings.groq_api_key,
        model=settings.groq_model,
        temperature=temperature,
        max_tokens=1500,
        timeout=30,
    )


def resolve_followup_question(
    question: str,
    conversation_context: str,
    llm: Any | None = None,
) -> str:
    """
    Resolve conversational references (e.g., 'them', 'those shipments', 'only BlueDart')
    into a clear standalone natural-language question using previous context.
    """
    if not conversation_context.strip():
        return question

    client = llm or get_groq_llm(temperature=0.0)
    system_prompt = (
        "You rewrite follow-up questions about a logistics database into clear, self-contained "
        "standalone questions using the conversation history.\n"
        "Rules:\n"
        "- Preserve ALL active filters/conditions from previous turns when the follow-up refines or drills into them "
        "(e.g., if previous turn was 'delayed shipments' and follow-up is 'Show only BlueDart shipments', "
        "rewrite to 'Show delayed shipments handled by BlueDart').\n"
        "- Resolve pronouns like 'them', 'those', 'they', 'their', 'same customer' explicitly.\n"
        "- If the new question starts a completely unrelated topic, return it as-is.\n"
        "- Output ONLY the rewritten standalone question, with no explanation or quotes."
    )
    user_prompt = (
        f"{conversation_context}\n\n"
        f"Latest User Question: {question}\n\n"
        "Standalone Question:"
    )

    try:
        response = client.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        rewritten = getattr(response, "content", "").strip().strip('"').strip("'")
        return rewritten or question
    except Exception as exc:
        logger.warning("Follow-up resolution failed, using original question: %s", exc)
        return question


def _extract_sql_from_response(text: str) -> str:
    """Extract clean SQL from an LLM response."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    fence_match = re.search(r"```(?:sql)?\s*(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    # Remove any leading labels like "SQL:" or "Query:"
    cleaned = re.sub(r"^(?:sql\s*query|sql|query)\s*:\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip().rstrip(";").strip()


def generate_sql(
    question: str,
    schema_text: str,
    relationship_summary: str,
    conversation_context: str = "",
    previous_error: str = "",
    llm: Any | None = None,
) -> str:
    """
    Dynamically generate a read-only SQL query for the user's question using the live schema.
    """
    client = llm or get_groq_llm(temperature=0.0)
    today_str = datetime.now().strftime("%Y-%m-%d")

    dialect_rules = (
        "Target SQL Dialect: SQLite.\n"
        "- Use SQLite date/time functions when needed, e.g., date('now'), strftime('%Y-%m', order_date), "
        "julianday(actual_delivery) - julianday(shipping_date), date('now', '-7 days'), date('now', 'start of month').\n"
    )

    system_prompt = (
        "You are an expert SQL engineer for an Indian logistics & supply-chain database.\n"
        "Your job is to convert the user's natural-language question into ONE safe, accurate, executable SELECT query.\n\n"
        f"Current Date: {today_str}\n"
        f"{dialect_rules}\n"
        "STRICT RULES:\n"
        "1. Generate ONLY a single read-only SELECT query (CTEs with WITH ... SELECT are allowed).\n"
        "2. NEVER generate INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, PRAGMA, ATTACH, or multiple statements.\n"
        "3. Use ONLY the exact table and column names from the provided database schema.\n"
        "4. Use explicit JOIN ... ON clauses following the provided foreign-key relationships.\n"
        "5. For 'latest tracking update' per shipment, use a window function (ROW_NUMBER() OVER (PARTITION BY shipment_id ORDER BY event_timestamp DESC)) or correlated MAX(event_timestamp) CTE.\n"
        "6. For delivery time calculations, use actual_delivery and shipping_date on delivered shipments where actual_delivery IS NOT NULL.\n"
        "7. For 'delayed shipments' (current status), filter by shipment_status = 'Delayed'. Only use actual_delivery > estimated_delivery when specifically asked about 'late deliveries' or 'delivered late'.\n"
        "8. For text filters (cities, partner names, statuses), use exact column values or case-insensitive matching (LOWER(col) = LOWER('...') or LIKE).\n"
        "9. Include meaningful column aliases for aggregations (e.g., total_orders, total_revenue, avg_delivery_days).\n"
        "10. Output ONLY the raw SQL query with no prose explanation."
    )

    prompt_parts = [
        f"LIVE DATABASE SCHEMA:\n{schema_text}",
        f"FOREIGN KEY RELATIONSHIPS:\n{relationship_summary}",
    ]
    if conversation_context.strip():
        prompt_parts.append(f"CONVERSATION CONTEXT:\n{conversation_context}")
    if previous_error.strip():
        prompt_parts.append(
            f"PREVIOUS ATTEMPT FAILED WITH ERROR:\n{previous_error}\n"
            "Fix the SQL query so it is valid against the exact schema and passes read-only AST validation."
        )
    prompt_parts.append(f"USER QUESTION:\n{question}")

    user_prompt = "\n\n".join(prompt_parts)

    response = client.invoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    )
    raw_content = getattr(response, "content", "")
    return _extract_sql_from_response(raw_content)
