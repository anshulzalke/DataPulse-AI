"""Automatic chart configuration generator for NL2SQL query results."""

from __future__ import annotations

from typing import Any

TIME_KEY_CANDIDATES = (
    "year_month",
    "full_date",
    "order_date",
    "date",
    "month_short",
    "month_name",
    "month",
    "quarter",
    "year",
)

CATEGORY_KEY_CANDIDATES = (
    "category",
    "region",
    "segment",
    "brand",
    "channel",
    "payment_method",
    "product_name",
    "country",
    "full_name",
    "sub_category",
    "order_status",
)

PREFERRED_Y_METRICS = (
    "net_revenue",
    "gross_revenue",
    "total_revenue",
    "revenue",
    "total_profit",
    "profit",
    "profit_margin_pct",
    "total_orders",
    "total_quantity",
    "avg_order_value",
    "revenue_share_pct",
    "mom_growth_pct",
)


def _humanize(col: str) -> str:
    return col.replace("_", " ").title()


class ChartGenerator:
    """Infers an appropriate Recharts-friendly chart configuration from SQL rows."""

    def generate(
        self,
        rows: list[dict[str, Any]],
        *,
        question: str = "",
        sql_query: str = "",
    ) -> dict[str, Any]:
        if not rows:
            return {
                "chart_type": "table",
                "title": "No Results",
                "x_key": None,
                "y_keys": [],
                "series": [],
                "data": [],
            }

        columns = list(rows[0].keys())
        numeric_cols = [
            col
            for col in columns
            if any(isinstance(r.get(col), (int, float)) and not isinstance(r.get(col), bool) for r in rows)
            and col not in ("year", "month", "quarter", "date_key", "revenue_rank")
        ]

        # Single-row aggregate result -> KPI card view
        if len(rows) == 1 and numeric_cols and len(columns) <= 6:
            y_keys = numeric_cols[:4]
            return {
                "chart_type": "kpi",
                "title": self._build_title(question, "Executive KPIs"),
                "x_key": None,
                "y_keys": y_keys,
                "series": [{"key": k, "label": _humanize(k)} for k in y_keys],
                "data": rows,
            }

        # Pick X-axis key (time dimension first, then categorical, then first non-numeric column)
        time_col = next((c for c in TIME_KEY_CANDIDATES if c in columns), None)
        cat_col = next((c for c in CATEGORY_KEY_CANDIDATES if c in columns), None)
        non_num_col = next((c for c in columns if c not in numeric_cols), None)

        x_key = time_col or cat_col or non_num_col
        if not x_key or not numeric_cols:
            return {
                "chart_type": "table",
                "title": self._build_title(question, "Query Results"),
                "x_key": x_key,
                "y_keys": numeric_cols[:3],
                "series": [{"key": k, "label": _humanize(k)} for k in numeric_cols[:3]],
                "data": rows[:100],
            }

        # Prioritize primary business metrics on Y axis
        ordered_y = [c for c in PREFERRED_Y_METRICS if c in numeric_cols]
        for c in numeric_cols:
            if c not in ordered_y:
                ordered_y.append(c)
        y_keys = ordered_y[:3]

        q_lower = question.lower()
        if time_col and x_key == time_col:
            chart_type = "line"
        elif (
            len(rows) <= 8
            and any(kw in q_lower for kw in ("share", "distribution", "breakdown", "proportion", "split"))
        ):
            chart_type = "pie"
            y_keys = y_keys[:1]
        else:
            chart_type = "bar"

        return {
            "chart_type": chart_type,
            "title": self._build_title(question, f"{_humanize(y_keys[0])} by {_humanize(x_key)}"),
            "x_key": x_key,
            "y_keys": y_keys,
            "series": [{"key": k, "label": _humanize(k)} for k in y_keys],
            "data": rows[:100],
        }

    @staticmethod
    def _build_title(question: str, fallback: str) -> str:
        clean = (question or "").strip().rstrip("?")
        if not clean:
            return fallback
        return clean[:80]
