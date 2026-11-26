"""Relationship discovery tool derived dynamically from SQLite foreign keys."""

from pathlib import Path
from typing import Any

from app.tools.schema_tool import get_schema


def get_relationships(db_path: Path | None = None) -> dict[str, Any]:
    """Return table relationships and recommended JOIN paths from the live schema."""
    schema = get_schema(db_path=db_path)
    relationships = schema["relationships"]
    join_hints = [
        f"{r['from_table']} JOIN {r['to_table']} ON {r['from_table']}.{r['from_column']} = {r['to_table']}.{r['to_column']}"
        for r in relationships
    ]
    return {
        "engine": schema["engine"],
        "relationships": relationships,
        "join_hints": join_hints,
        "relationship_summary": "\n".join(join_hints),
    }
