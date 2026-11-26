"""AST-based SQL validation tool using SQLGlot."""

from typing import Any

import sqlglot
from sqlglot import exp

from app.config import get_settings
from app.tools.schema_tool import get_schema

FORBIDDEN_AST_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Merge,
    exp.Grant,
    exp.Copy,
    exp.LoadData,
    exp.Attach,
    exp.Detach,
    exp.Pragma,
    exp.Set,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.Into,
)

# Check optional sqlglot expression types safely across versions
for _opt_name in ("TruncateTable", "Truncate", "Use", "Revoke", "Analyze", "Vacuum"):
    _cls = getattr(exp, _opt_name, None)
    if _cls is not None:
        FORBIDDEN_AST_TYPES = FORBIDDEN_AST_TYPES + (_cls,)

ALLOWED_ROOT_TYPES = (
    exp.Select,
    exp.Union,
    exp.Intersect,
    exp.Except,
    exp.Subquery,
)

FORBIDDEN_FUNCTIONS = {
    "load_extension",
    "sqlite_master",
    "sqlite_schema",
    "sqlite_temp_master",
    "randomblob",
    "zeroblob",
    "read_csv",
    "read_csv_auto",
    "read_parquet",
    "read_json",
    "read_text",
    "read_blob",
    "glob",
    "getenv",
    "system",
    "exec",
    "eval",
    "copy_to",
    "pragma_table_info",
}

FORBIDDEN_TABLE_PREFIXES = (
    "sqlite_",
    "pg_",
    "information_schema",
)


def _strip_sql_markdown(raw_sql: str) -> str:
    cleaned = raw_sql.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned.rstrip(";").strip()


def validate_sql(
    query: str,
    allowed_tables: set[str] | list[str] | None = None,
    max_rows: int | None = None,
) -> dict[str, Any]:
    """
    Validate a SQL query using SQLGlot's full syntax tree.

    Only single read-only SELECT / CTE / set-operation queries against known tables
    are approved. Mutating statements, multi-statements, system tables, and unsafe
    functions are rejected.
    """
    settings = get_settings()
    row_limit = max_rows or settings.max_result_rows
    sqlglot_dialect = "sqlite"

    if not query or not isinstance(query, str) or not query.strip():
        return {
            "valid": False,
            "validation_status": "rejected",
            "error": "SQL query cannot be empty.",
            "normalized_sql": "",
            "referenced_tables": [],
        }

    cleaned_sql = _strip_sql_markdown(query)
    if not cleaned_sql:
        return {
            "valid": False,
            "validation_status": "rejected",
            "error": "SQL query is empty after trimming.",
            "normalized_sql": "",
            "referenced_tables": [],
        }

    try:
        parsed_statements = sqlglot.parse(cleaned_sql, read=sqlglot_dialect)
    except sqlglot.errors.ParseError as exc:
        return {
            "valid": False,
            "validation_status": "rejected",
            "error": f"SQL syntax parse error: {exc}",
            "normalized_sql": "",
            "referenced_tables": [],
        }

    # Filter out empty/None statements and enforce single statement
    statements = [stmt for stmt in parsed_statements if stmt is not None]
    if len(statements) != 1:
        return {
            "valid": False,
            "validation_status": "rejected",
            "error": "Multiple SQL statements or empty statements are not allowed.",
            "normalized_sql": "",
            "referenced_tables": [],
        }

    ast = statements[0]

    # Root expression must be a read-only SELECT / set-operation / subquery
    if not isinstance(ast, ALLOWED_ROOT_TYPES):
        return {
            "valid": False,
            "validation_status": "rejected",
            "error": f"Only read-only SELECT queries are permitted (got {type(ast).__name__}).",
            "normalized_sql": "",
            "referenced_tables": [],
        }

    # Walk entire AST to forbid any dangerous node or function
    for node in ast.walk():
        if isinstance(node, FORBIDDEN_AST_TYPES):
            return {
                "valid": False,
                "validation_status": "rejected",
                "error": f"Forbidden SQL operation detected: {type(node).__name__}.",
                "normalized_sql": "",
                "referenced_tables": [],
            }
        if isinstance(node, exp.Anonymous):
            fn_name = (node.name or "").lower()
            if fn_name in FORBIDDEN_FUNCTIONS:
                return {
                    "valid": False,
                    "validation_status": "rejected",
                    "error": f"Forbidden SQL function detected: {fn_name}.",
                    "normalized_sql": "",
                    "referenced_tables": [],
                }
        if isinstance(node, exp.Func):
            fn_sql_name = node.sql_name().lower()
            if fn_sql_name in FORBIDDEN_FUNCTIONS:
                return {
                    "valid": False,
                    "validation_status": "rejected",
                    "error": f"Forbidden SQL function detected: {fn_sql_name}.",
                    "normalized_sql": "",
                    "referenced_tables": [],
                }

    # Collect CTE names so they are not mistaken for physical tables
    cte_names = {
        cte.alias_or_name.lower()
        for cte in ast.find_all(exp.CTE)
        if cte.alias_or_name
    }

    # Resolve allowed physical tables dynamically if not provided
    if allowed_tables is None:
        schema = get_schema()
        allowed_map = {t.lower(): t for t in schema["allowed_tables"]}
    else:
        allowed_map = {t.lower(): t for t in allowed_tables}

    referenced_tables: list[str] = []
    for table_node in ast.find_all(exp.Table):
        if table_node.db:
            db_prefix = table_node.db.lower()
            if any(db_prefix.startswith(p) for p in FORBIDDEN_TABLE_PREFIXES):
                return {
                    "valid": False,
                    "validation_status": "rejected",
                    "error": f"Access to system schema '{table_node.db}' is forbidden.",
                    "normalized_sql": "",
                    "referenced_tables": [],
                }
            return {
                "valid": False,
                "validation_status": "rejected",
                "error": f"Cross-schema table reference '{table_node.db}.{table_node.name}' is not allowed.",
                "normalized_sql": "",
                "referenced_tables": [],
            }

        tname = (table_node.name or "").strip()
        tname_lower = tname.lower()
        if not tname or tname_lower in cte_names:
            continue

        if any(tname_lower.startswith(p) for p in FORBIDDEN_TABLE_PREFIXES):
            return {
                "valid": False,
                "validation_status": "rejected",
                "error": f"Access to system table '{tname}' is forbidden.",
                "normalized_sql": "",
                "referenced_tables": [],
            }

        if tname_lower not in allowed_map:
            return {
                "valid": False,
                "validation_status": "rejected",
                "error": f"Unknown or unauthorized table referenced: '{tname}'.",
                "normalized_sql": "",
                "referenced_tables": [],
            }

        canonical = allowed_map[tname_lower]
        if canonical not in referenced_tables:
            referenced_tables.append(canonical)

    # Enforce maximum LIMIT on top-level query
    limit_node = ast.args.get("limit")
    if limit_node is None and isinstance(ast, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        ast = ast.limit(row_limit)
    elif limit_node is not None and isinstance(limit_node.expression, exp.Literal):
        try:
            requested_limit = int(limit_node.expression.this)
            if requested_limit > row_limit or requested_limit < 0:
                ast.set("limit", exp.Limit(expression=exp.Literal.number(row_limit)))
        except (ValueError, TypeError):
            pass

    normalized_sql = ast.sql(dialect=sqlglot_dialect)
    return {
        "valid": True,
        "validation_status": "approved",
        "error": None,
        "normalized_sql": normalized_sql,
        "referenced_tables": referenced_tables,
    }
