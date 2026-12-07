"""Natural-Language to Read-Only PostgreSQL (NL2SQL) query service."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, get_settings
from backend.app.core.security import validate_readonly_sql
from backend.app.services.chart_generator import ChartGenerator

STAR_SCHEMA_PROMPT = """You are a PostgreSQL analytics assistant for DataPulse AI.
Convert the user's business question into ONE valid, read-only PostgreSQL SELECT (or WITH) query.

STRICT RULES:
1. Only query tables and views inside the `dw` schema:
   - dw.dim_customers(customer_key, customer_id, full_name, email, segment, city, state, country, region, signup_date, is_active)
   - dw.dim_products(product_key, product_id, sku, product_name, category, sub_category, brand, unit_cost, unit_price, profit_margin, is_active)
   - dw.dim_date(date_key, full_date, year, quarter, month, month_name, month_short, year_month, week_of_year, day_name, is_weekend, fiscal_year, fiscal_quarter)
   - dw.fact_sales(sales_key, order_id, order_line_id, date_key, customer_key, product_key, region, country, channel, payment_method, order_status, currency, quantity, unit_price, unit_cost, discount_amount, tax_amount, gross_amount, net_amount, cost_amount, profit_amount)
   - dw.vw_monthly_sales(year, month, month_name, month_short, year_month, total_orders, unique_customers, total_quantity, gross_revenue, total_discounts, net_revenue, total_cost, total_profit, profit_margin_pct, avg_order_value, mom_growth_pct)
   - dw.vw_category_performance(category, product_count, brand_count, total_orders, total_quantity, gross_revenue, net_revenue, total_cost, total_profit, profit_margin_pct, avg_unit_price, revenue_share_pct, revenue_rank)
   - dw.vw_regional_sales(region, country_count, unique_customers, total_orders, total_quantity, gross_revenue, net_revenue, total_cost, total_profit, profit_margin_pct, avg_order_value, revenue_share_pct, revenue_rank)
2. NEVER use INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE, GRANT, or stacked queries.
3. Return ONLY the raw PostgreSQL query, with no markdown fences or explanation.
"""


def _serialize_value(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


def _strip_markdown_fences(raw: str) -> str:
    cleaned = raw.strip()
    fence_match = re.search(r"```(?:sql)?\s*(.*?)```", cleaned, re.IGNORECASE | re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


class NL2SQLService:
    """Translates natural-language questions into validated read-only dw.* queries."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.chart_generator = ChartGenerator()

    def generate_sql(self, question: str) -> str:
        """Generate a PostgreSQL query via OpenAI LLM or deterministic intent fallback."""
        if self.settings.has_valid_openai_key:
            try:
                from langchain_openai import ChatOpenAI

                llm = ChatOpenAI(
                    model=self.settings.openai_model,
                    api_key=self.settings.openai_api_key,
                    temperature=0,
                )
                response = llm.invoke(
                    [
                        ("system", STAR_SCHEMA_PROMPT),
                        ("human", question),
                    ]
                )
                raw_sql = _strip_markdown_fences(str(response.content))
                if raw_sql:
                    return raw_sql
            except Exception:  # noqa: BLE001 - fall back deterministically if LLM fails
                pass

        return self._fallback_rule_based_sql(question)

    @staticmethod
    def _fallback_rule_based_sql(question: str) -> str:
        """Deterministic SQL template router for common executive analytics questions."""
        q = question.lower()

        if any(kw in q for kw in ("month", "monthly", "trend", "over time", "growth", "mom")):
            return (
                "SELECT year_month, total_orders, unique_customers, net_revenue, "
                "total_profit, profit_margin_pct, mom_growth_pct "
                "FROM dw.vw_monthly_sales "
                "ORDER BY year, month"
            )

        if any(kw in q for kw in ("category", "categories", "margin by category")):
            return (
                "SELECT category, total_orders, total_quantity, net_revenue, "
                "total_profit, profit_margin_pct, revenue_share_pct, revenue_rank "
                "FROM dw.vw_category_performance "
                "ORDER BY net_revenue DESC"
            )

        if any(kw in q for kw in ("region", "regional", "geography", "territory", "country")):
            return (
                "SELECT region, unique_customers, total_orders, net_revenue, "
                "total_profit, profit_margin_pct, avg_order_value, revenue_share_pct "
                "FROM dw.vw_regional_sales "
                "ORDER BY net_revenue DESC"
            )

        if any(kw in q for kw in ("product", "sku", "item", "best selling", "top selling")):
            return (
                "SELECT p.product_name, p.category, p.brand, "
                "SUM(f.quantity) AS total_quantity, "
                "ROUND(SUM(f.net_amount), 2) AS net_revenue, "
                "ROUND(SUM(f.profit_amount), 2) AS total_profit "
                "FROM dw.fact_sales f "
                "JOIN dw.dim_products p ON f.product_key = p.product_key "
                "GROUP BY p.product_name, p.category, p.brand "
                "ORDER BY net_revenue DESC "
                "LIMIT 10"
            )

        if any(kw in q for kw in ("segment", "customer")):
            return (
                "SELECT COALESCE(c.segment, 'Unknown') AS segment, "
                "COUNT(DISTINCT c.customer_key) AS unique_customers, "
                "COUNT(DISTINCT f.order_id) AS total_orders, "
                "ROUND(SUM(f.net_amount), 2) AS net_revenue, "
                "ROUND(SUM(f.profit_amount), 2) AS total_profit "
                "FROM dw.fact_sales f "
                "JOIN dw.dim_customers c ON f.customer_key = c.customer_key "
                "GROUP BY COALESCE(c.segment, 'Unknown') "
                "ORDER BY net_revenue DESC"
            )

        if any(kw in q for kw in ("channel", "payment")):
            group_col = "payment_method" if "payment" in q else "channel"
            return (
                f"SELECT COALESCE({group_col}, 'Unknown') AS {group_col}, "
                "COUNT(DISTINCT order_id) AS total_orders, "
                "ROUND(SUM(net_amount), 2) AS net_revenue, "
                "ROUND(SUM(profit_amount), 2) AS total_profit "
                "FROM dw.fact_sales "
                f"GROUP BY COALESCE({group_col}, 'Unknown') "
                "ORDER BY net_revenue DESC"
            )

        return (
            "SELECT COUNT(DISTINCT order_id) AS total_orders, "
            "COUNT(DISTINCT customer_key) AS unique_customers, "
            "COALESCE(SUM(quantity), 0) AS total_quantity, "
            "ROUND(COALESCE(SUM(gross_amount), 0), 2) AS gross_revenue, "
            "ROUND(COALESCE(SUM(net_amount), 0), 2) AS net_revenue, "
            "ROUND(COALESCE(SUM(profit_amount), 0), 2) AS total_profit "
            "FROM dw.fact_sales"
        )

    def _summarize_results(self, question: str, sql_query: str, rows: list[dict[str, Any]]) -> str:
        if not rows:
            return "The query executed successfully against the data warehouse and returned 0 matching rows."

        if self.settings.has_valid_openai_key:
            try:
                from langchain_openai import ChatOpenAI

                llm = ChatOpenAI(
                    model=self.settings.openai_model,
                    api_key=self.settings.openai_api_key,
                    temperature=0.2,
                )
                preview = rows[:15]
                resp = llm.invoke(
                    [
                        (
                            "system",
                            "Summarize the SQL query results clearly in 2-3 concise executive sentences using only numbers present in the rows.",
                        ),
                        (
                            "human",
                            f"Question: {question}\nSQL: {sql_query}\nRows (up to 15): {preview}",
                        ),
                    ]
                )
                if resp.content:
                    return str(resp.content).strip()
            except Exception:  # noqa: BLE001
                pass

        top = rows[0]
        if len(rows) == 1:
            metrics = ", ".join(f"{k}={v}" for k, v in list(top.items())[:5])
            return f"Warehouse summary for '{question}': {metrics}."

        first_label_col = next(
            (k for k, v in top.items() if not isinstance(v, (int, float)) or isinstance(v, bool)),
            list(top.keys())[0],
        )
        first_metric_col = next(
            (k for k, v in top.items() if isinstance(v, (int, float)) and not isinstance(v, bool)),
            None,
        )
        if first_metric_col:
            return (
                f"Returned {len(rows)} rows. Top entry is '{top.get(first_label_col)}' "
                f"with {first_metric_col}={top.get(first_metric_col)}."
            )
        return f"Returned {len(rows)} rows from the DataPulse AI Star Schema."

    def ask(self, db: Session, question: str) -> dict[str, Any]:
        """Generate SQL, enforce read-only security guard, execute, and return structured response."""
        raw_sql = self.generate_sql(question)
        validated_sql = validate_readonly_sql(raw_sql)

        result = db.execute(text(validated_sql))
        columns = list(result.keys())
        rows = [
            {col: _serialize_value(val) for col, val in zip(columns, row)}
            for row in result.fetchall()
        ]

        chart_config = self.chart_generator.generate(
            rows, question=question, sql_query=validated_sql
        )
        summary = self._summarize_results(question, validated_sql, rows)

        return {
            "sql_query": validated_sql,
            "rows": rows,
            "chart_config": chart_config,
            "summary": summary,
        }
