"""Dynamic schema discovery tool for SQLite."""

from pathlib import Path
from typing import Any

from app.database.connection import get_readonly_sqlite_connection


def _discover_sqlite_schema(db_path: Path | None = None) -> dict[str, Any]:
    tables: list[dict[str, Any]] = []
    relationships: list[dict[str, str]] = []

    with get_readonly_sqlite_connection(db_path=db_path) as conn:
        cursor = conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY rowid;
            """
        )
        table_names = [row["name"] for row in cursor.fetchall()]

        for table_name in table_names:
            col_rows = conn.execute(f'PRAGMA table_info("{table_name}");').fetchall()
            fk_rows = conn.execute(f'PRAGMA foreign_key_list("{table_name}");').fetchall()
            row_count = conn.execute(f'SELECT COUNT(*) AS cnt FROM "{table_name}";').fetchone()["cnt"]

            columns = []
            primary_keys = []
            for col in col_rows:
                is_pk = bool(col["pk"])
                if is_pk:
                    primary_keys.append(col["name"])
                columns.append(
                    {
                        "name": col["name"],
                        "type": col["type"] or "TEXT",
                        "nullable": not bool(col["notnull"]),
                        "primary_key": is_pk,
                        "default": col["dflt_value"],
                    }
                )

            foreign_keys = []
            for fk in fk_rows:
                fk_info = {
                    "from_column": fk["from"],
                    "to_table": fk["table"],
                    "to_column": fk["to"],
                }
                foreign_keys.append(fk_info)
                relationships.append(
                    {
                        "from_table": table_name,
                        "from_column": fk["from"],
                        "to_table": fk["table"],
                        "to_column": fk["to"],
                        "relationship_type": "many-to-one",
                    }
                )

            tables.append(
                {
                    "name": table_name,
                    "columns": columns,
                    "primary_keys": primary_keys,
                    "foreign_keys": foreign_keys,
                    "row_count": row_count,
                }
            )

    return {"engine": "sqlite", "tables": tables, "relationships": relationships}


def _format_schema_text(schema_data: dict[str, Any]) -> str:
    lines = ["Database Engine: SQLite", "Tables:"]
    for table in schema_data["tables"]:
        lines.append(f"\nTABLE {table['name']} (rows: {table['row_count']}):")
        for col in table["columns"]:
            flags = []
            if col["primary_key"]:
                flags.append("PRIMARY KEY")
            if not col["nullable"]:
                flags.append("NOT NULL")
            for fk in table["foreign_keys"]:
                if fk["from_column"] == col["name"]:
                    flags.append(f"FK -> {fk['to_table']}.{fk['to_column']}")
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            lines.append(f"  - {col['name']} ({col['type']}){flag_str}")

    if schema_data["relationships"]:
        lines.append("\nTable Relationships:")
        for rel in schema_data["relationships"]:
            lines.append(
                f"  - {rel['from_table']}.{rel['from_column']} -> "
                f"{rel['to_table']}.{rel['to_column']} ({rel['relationship_type']})"
            )
    return "\n".join(lines)


def get_schema(db_path: Path | None = None) -> dict[str, Any]:
    """Discover live SQLite database tables, columns, data types, keys, and relationships."""
    schema_data = _discover_sqlite_schema(db_path=db_path)
    schema_data["allowed_tables"] = [t["name"] for t in schema_data["tables"]]
    schema_data["schema_text"] = _format_schema_text(schema_data)
    return schema_data
