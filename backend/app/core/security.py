"""Strict read-only SQL validation guard for NL2SQL query execution."""

from __future__ import annotations

import re

ALLOWED_DW_RELATIONS: frozenset[str] = frozenset(
    {
        "dw.fact_sales",
        "dw.dim_customers",
        "dw.dim_products",
        "dw.dim_date",
        "dw.vw_monthly_sales",
        "dw.vw_category_performance",
        "dw.vw_regional_sales",
    }
)

FORBIDDEN_KEYWORDS: tuple[str, ...] = (
    "DROP",
    "DELETE",
    "UPDATE",
    "INSERT",
    "ALTER",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "CREATE",
    "REPLACE",
    "MERGE",
    "UPSERT",
    "CALL",
    "EXECUTE",
    "EXEC",
    "DO",
    "COPY",
    "VACUUM",
    "ANALYZE",
    "CLUSTER",
    "REINDEX",
    "LOCK",
    "SET",
    "RESET",
    "COMMENT",
    "SECURITY",
    "PG_SLEEP",
    "PG_READ_FILE",
    "PG_LS_DIR",
    "DBLINK",
    "LO_IMPORT",
    "LO_EXPORT",
)

FORBIDDEN_KEYWORD_PATTERN = re.compile(
    r"\b(" + "|".join(FORBIDDEN_KEYWORDS) + r")\b", re.IGNORECASE
)
FORBIDDEN_SCHEMA_PATTERN = re.compile(
    r"\b(ops|staging|pg_catalog|information_schema)\s*\.", re.IGNORECASE
)
SQL_FUNC_WITH_FROM_PATTERN = re.compile(
    r"\b(?:EXTRACT|TRIM|SUBSTRING)\s*\([^()]*\)", re.IGNORECASE
)
CTE_DEF_PATTERN = re.compile(
    r"(?:\bWITH\b|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*(?:\([^)]*\))?\s+AS\s*\(",
    re.IGNORECASE,
)
FROM_JOIN_PATTERN = re.compile(
    r"\b(?:FROM|JOIN)\s+([a-zA-Z_\"][a-zA-Z0-9_.\"]*)",
    re.IGNORECASE,
)


class SQLSecurityError(ValueError):
    """Raised when a generated or user-supplied SQL query violates read-only policy."""


def _mask_string_literals_and_strip_comments(sql: str) -> str:
    """Remove SQL comments and replace single-quoted string contents with placeholders.

    Preserves SQL structure outside string literals so keyword and semicolon checks
    neither miss comment-hidden statements nor falsely trigger on string literal values.
    """
    out: list[str] = []
    i = 0
    n = len(sql)

    while i < n:
        ch = sql[i]

        # Single-line comment -- ...
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            out.append(" ")
            continue

        # Block comment /* ... */
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            end = sql.find("*/", i + 2)
            if end == -1:
                raise SQLSecurityError("Unclosed SQL block comment detected.")
            i = end + 2
            out.append(" ")
            continue

        # Single-quoted string literal '...'
        if ch == "'":
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(" '' ")
            continue

        # Dollar-quoted string $$...$$ (block PostgreSQL DO/function tricks)
        if ch == "$" and (i + 1 < n and (sql[i + 1] == "$" or sql[i + 1].isalpha())):
            raise SQLSecurityError("Dollar-quoted SQL blocks are not permitted.")

        out.append(ch)
        i += 1

    return "".join(out)


def _strip_sql_comments_preserving_literals(sql: str) -> str:
    """Strip SQL comments while keeping original SQL literals intact for execution."""
    out: list[str] = []
    i = 0
    n = len(sql)

    while i < n:
        ch = sql[i]
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            out.append(" ")
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            end = sql.find("*/", i + 2)
            if end == -1:
                raise SQLSecurityError("Unclosed SQL block comment detected.")
            i = end + 2
            out.append(" ")
            continue
        if ch == "'":
            start = i
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(sql[start:i])
            continue
        out.append(ch)
        i += 1

    return "".join(out)


def validate_readonly_sql(
    sql: str,
    *,
    allowed_relations: frozenset[str] = ALLOWED_DW_RELATIONS,
    default_limit: int | None = 500,
) -> str:
    """Validate that sql is a single read-only SELECT/WITH query against dw.* relations.

    Raises SQLSecurityError on any mutating keyword, stacked query, or non-dw table access.
    Returns the sanitized SQL query ready for read-only execution.
    """
    if not sql or not sql.strip():
        raise SQLSecurityError("SQL query must not be empty.")

    masked = _mask_string_literals_and_strip_comments(sql).strip()
    clean_exec_sql = _strip_sql_comments_preserving_literals(sql).strip()

    # Strip at most one trailing semicolon
    if masked.endswith(";"):
        masked = masked[:-1].strip()
    if clean_exec_sql.endswith(";"):
        clean_exec_sql = clean_exec_sql[:-1].strip()

    if not masked:
        raise SQLSecurityError("SQL query contains no executable statement.")

    # Block stacked queries (any remaining semicolon outside string literals)
    if ";" in masked:
        raise SQLSecurityError("Stacked SQL queries (multiple statements) are forbidden.")

    # Must begin with SELECT or WITH
    first_token_match = re.match(r"^\(?\s*([a-zA-Z_]+)\b", masked)
    if not first_token_match or first_token_match.group(1).upper() not in ("SELECT", "WITH"):
        raise SQLSecurityError("Only read-only SELECT or WITH queries are permitted.")

    # Block dangerous DDL / DML / DCL / system keywords
    forbidden_match = FORBIDDEN_KEYWORD_PATTERN.search(masked)
    if forbidden_match:
        raise SQLSecurityError(
            f"Forbidden SQL keyword detected: '{forbidden_match.group(1).upper()}'."
        )

    # Block direct references to restricted schemas (ops, staging, system catalogs)
    schema_match = FORBIDDEN_SCHEMA_PATTERN.search(masked)
    if schema_match:
        raise SQLSecurityError(
            f"Access denied for schema '{schema_match.group(1).lower()}'. Only dw.* is permitted."
        )

    # Collect CTE names so references to CTEs in FROM/JOIN are allowed
    cte_names = {m.group(1).lower() for m in CTE_DEF_PATTERN.finditer(masked)}

    # Remove EXTRACT(... FROM ...), TRIM(... FROM ...), SUBSTRING(... FROM ...) before scanning FROM/JOIN
    masked_for_relations = SQL_FUNC_WITH_FROM_PATTERN.sub(" __func__ ", masked)

    # Validate every FROM / JOIN target relation
    referenced = [m.group(1) for m in FROM_JOIN_PATTERN.finditer(masked_for_relations)]
    if not referenced:
        raise SQLSecurityError("Query must reference at least one allowed dw.* table or view.")

    for raw_rel in referenced:
        normalized = raw_rel.replace('"', "").strip().lower()
        if normalized == "(":
            continue
        if normalized in cte_names:
            continue
        if not normalized.startswith("dw."):
            raise SQLSecurityError(
                f"Access denied for relation '{raw_rel}'. Only dw.* tables and views are allowed."
            )
        if normalized not in allowed_relations:
            raise SQLSecurityError(
                f"Relation '{raw_rel}' is not in the permitted dw.* allowlist."
            )

    if default_limit is not None and not re.search(r"\bLIMIT\b", masked, re.IGNORECASE):
        clean_exec_sql = f"{clean_exec_sql} LIMIT {int(default_limit)}"

    return clean_exec_sql
