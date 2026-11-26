"""Result explanation tool."""

import json
import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

logger = logging.getLogger(__name__)


def explain_results(
    question: str,
    sql_query: str,
    results: list[dict[str, Any]],
    row_count: int,
    execution_status: str,
    error: str | None = None,
    llm: Any | None = None,
) -> str:
    """
    Convert retrieved database records into a clear, factual natural-language explanation.
    Strictly avoids fabricating data not present in results and explicitly reports errors/empty sets.
    """
    if execution_status != "success":
        return (
            f"I could not retrieve results from the database because the query "
            f"{'was rejected during validation' if execution_status == 'blocked' else 'failed to execute'}: "
            f"{error or 'Unknown database error'}."
        )

    if row_count == 0 or not results:
        return (
            "I queried the logistics database, and no matching records were found for your request."
        )

    preview_rows = results[:25]
    results_json = json.dumps(preview_rows, indent=2, default=str)

    if llm is None:
        return _deterministic_summary(question, results, row_count)

    system_prompt = (
        "You are LogiAI, an accurate logistics data analyst. "
        "Explain the SQL query results clearly and concisely in natural language (Markdown). "
        "CRITICAL RULES:\n"
        "1. ONLY state facts, counts, names, amounts (in INR ₹ where appropriate), and statuses that appear in the provided query results.\n"
        "2. NEVER invent, estimate, or extrapolate rows or values not present in the results.\n"
        "3. State the exact number of returned rows when summarizing.\n"
        "4. Highlight key insights concisely without repeating every cell verbatim if there are many rows."
    )
    user_prompt = (
        f"User Question: {question}\n\n"
        f"Executed SQL:\n```sql\n{sql_query}\n```\n\n"
        f"Total Returned Rows: {row_count}\n"
        f"Rows Preview (up to 25 rows):\n{results_json}"
    )

    try:
        response = llm.invoke(
            [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        )
        content = getattr(response, "content", "")
        if isinstance(content, str) and content.strip():
            return content.strip()
    except Exception as exc:
        logger.warning("LLM explanation failed, falling back to factual summary: %s", exc)

    return _deterministic_summary(question, results, row_count)


def _deterministic_summary(
    question: str, results: list[dict[str, Any]], row_count: int
) -> str:
    if row_count == 1 and len(results[0]) == 1:
        col, val = next(iter(results[0].items()))
        return f"The query returned **{col}**: **{val}**."
    cols = ", ".join(results[0].keys())
    return (
        f"I found **{row_count}** matching record(s) for your question "
        f"with columns: `{cols}`. Review the structured results table below for full details."
    )
