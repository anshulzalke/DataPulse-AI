"""Warehouse analytics and ops monitoring query service."""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _to_json_val(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


def _rows_to_dicts(result: Any) -> list[dict[str, Any]]:
    cols = list(result.keys())
    return [
        {c: _to_json_val(v) for c, v in zip(cols, row)}
        for row in result.fetchall()
    ]


class MonitoringService:
    """Provides analytics KPIs, pipeline telemetry, and data quality audit queries."""

    def get_kpis(self, db: Session) -> dict[str, Any]:
        """Compute headline KPIs from dw.fact_sales, dw.dim_customers, and dw.dim_products."""
        sales_row = db.execute(
            text(
                """
                SELECT
                    COALESCE(SUM(net_amount), 0)    AS total_revenue,
                    COALESCE(SUM(gross_amount), 0)  AS gross_revenue,
                    COALESCE(SUM(profit_amount), 0) AS total_profit,
                    COUNT(DISTINCT order_id)        AS total_orders,
                    COALESCE(SUM(quantity), 0)      AS total_units_sold
                FROM dw.fact_sales
                WHERE LOWER(COALESCE(order_status, 'completed')) <> 'cancelled'
                """
            )
        ).fetchone()

        cust_count = int(
            db.execute(text("SELECT COUNT(*) FROM dw.dim_customers WHERE is_active = TRUE")).scalar_one()
        )
        prod_count = int(
            db.execute(text("SELECT COUNT(*) FROM dw.dim_products WHERE is_active = TRUE")).scalar_one()
        )

        total_rev = float(sales_row[0] or 0) if sales_row else 0.0
        gross_rev = float(sales_row[1] or 0) if sales_row else 0.0
        total_profit = float(sales_row[2] or 0) if sales_row else 0.0
        total_orders = int(sales_row[3] or 0) if sales_row else 0
        total_units = int(sales_row[4] or 0) if sales_row else 0

        margin_pct = round((total_profit / total_rev) * 100.0, 2) if total_rev > 0 else 0.0
        aov = round(total_rev / total_orders, 2) if total_orders > 0 else 0.0

        return {
            "total_revenue": round(total_rev, 2),
            "gross_revenue": round(gross_rev, 2),
            "total_profit": round(total_profit, 2),
            "profit_margin_pct": margin_pct,
            "total_orders": total_orders,
            "total_units_sold": total_units,
            "avg_order_value": aov,
            "total_customers": cust_count,
            "active_products": prod_count,
        }

    def get_monthly_sales(
        self, db: Session, *, year: int | None = None, limit: int = 36
    ) -> list[dict[str, Any]]:
        """Query dw.vw_monthly_sales with optional year filter."""
        if year is not None:
            sql = text(
                "SELECT * FROM dw.vw_monthly_sales WHERE year = :year ORDER BY year, month LIMIT :limit"
            )
            res = db.execute(sql, {"year": year, "limit": limit})
        else:
            sql = text("SELECT * FROM dw.vw_monthly_sales ORDER BY year, month LIMIT :limit")
            res = db.execute(sql, {"limit": limit})
        return _rows_to_dicts(res)

    def get_category_performance(self, db: Session) -> list[dict[str, Any]]:
        """Query dw.vw_category_performance ordered by net_revenue DESC."""
        res = db.execute(text("SELECT * FROM dw.vw_category_performance ORDER BY net_revenue DESC"))
        return _rows_to_dicts(res)

    def get_regional_sales(self, db: Session) -> list[dict[str, Any]]:
        """Query dw.vw_regional_sales ordered by net_revenue DESC."""
        res = db.execute(text("SELECT * FROM dw.vw_regional_sales ORDER BY net_revenue DESC"))
        return _rows_to_dicts(res)

    def get_analytics_overview(self, db: Session) -> dict[str, Any]:
        """Return combined KPIs and analytical view datasets for the executive dashboard."""
        return {
            "kpis": self.get_kpis(db),
            "monthly_sales": self.get_monthly_sales(db),
            "category_performance": self.get_category_performance(db),
            "regional_sales": self.get_regional_sales(db),
        }

    def get_pipeline_runs(
        self, db: Session, *, limit: int = 50, status: str | None = None
    ) -> dict[str, Any]:
        """Query ops.pipeline_runs and aggregate operational health metrics."""
        if status:
            sql = text(
                """
                SELECT
                    run_id, pipeline_name, dag_id, task_id, execution_id,
                    status, trigger_type, started_at, completed_at, duration_seconds,
                    records_extracted, records_transformed, records_loaded,
                    records_rejected, error_message, metadata
                FROM ops.pipeline_runs
                WHERE status = :status
                ORDER BY started_at DESC
                LIMIT :limit
                """
            )
            res = db.execute(sql, {"status": status, "limit": limit})
        else:
            sql = text(
                """
                SELECT
                    run_id, pipeline_name, dag_id, task_id, execution_id,
                    status, trigger_type, started_at, completed_at, duration_seconds,
                    records_extracted, records_transformed, records_loaded,
                    records_rejected, error_message, metadata
                FROM ops.pipeline_runs
                ORDER BY started_at DESC
                LIMIT :limit
                """
            )
            res = db.execute(sql, {"limit": limit})

        runs = _rows_to_dicts(res)
        for run in runs:
            if isinstance(run.get("metadata"), str):
                run["metadata"] = json.loads(run["metadata"])
            elif run.get("metadata") is None:
                run["metadata"] = {}

        total = len(runs)
        successful = sum(1 for r in runs if r["status"] == "success")
        partial = sum(1 for r in runs if r["status"] == "partial_success")
        failed = sum(1 for r in runs if r["status"] == "failed")
        durations = [float(r["duration_seconds"]) for r in runs if r.get("duration_seconds") is not None]

        summary = {
            "total_runs": total,
            "successful_runs": successful,
            "failed_runs": failed,
            "partial_success_runs": partial,
            "success_rate_pct": round(((successful + partial) / total) * 100.0, 2) if total > 0 else 0.0,
            "avg_duration_seconds": round(sum(durations) / len(durations), 3) if durations else 0.0,
            "total_records_loaded": sum(int(r.get("records_loaded") or 0) for r in runs),
            "total_records_rejected": sum(int(r.get("records_rejected") or 0) for r in runs),
            "latest_status": runs[0]["status"] if runs else None,
        }
        return {"summary": summary, "runs": runs}

    def get_data_quality_logs(
        self,
        db: Session,
        *,
        limit: int = 100,
        status: str | None = None,
        table_name: str | None = None,
    ) -> dict[str, Any]:
        """Query ops.data_quality_logs and compute quality summary statistics."""
        filters = []
        params: dict[str, Any] = {"limit": limit}
        if status:
            filters.append("status = :status")
            params["status"] = status
        if table_name:
            filters.append("table_name = :table_name")
            params["table_name"] = table_name

        where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""
        sql = text(
            f"""
            SELECT
                log_id, run_id, schema_name, table_name, rule_name, rule_type,
                severity, status, records_checked, records_failed, failure_rate,
                sample_failures, details, checked_at
            FROM ops.data_quality_logs
            {where_clause}
            ORDER BY checked_at DESC, log_id DESC
            LIMIT :limit
            """
        )
        logs = _rows_to_dicts(db.execute(sql, params))
        for item in logs:
            if isinstance(item.get("sample_failures"), str):
                item["sample_failures"] = json.loads(item["sample_failures"])
            elif item.get("sample_failures") is None:
                item["sample_failures"] = []

        total = len(logs)
        passed = sum(1 for item in logs if item["status"] == "passed")
        warned = sum(1 for item in logs if item["status"] == "warned")
        failed = sum(1 for item in logs if item["status"] == "failed")

        summary = {
            "total_checks": total,
            "passed_checks": passed,
            "warned_checks": warned,
            "failed_checks": failed,
            "pass_rate_pct": round((passed / total) * 100.0, 2) if total > 0 else 0.0,
            "total_records_checked": sum(int(item.get("records_checked") or 0) for item in logs),
            "total_records_failed": sum(int(item.get("records_failed") or 0) for item in logs),
        }
        return {"summary": summary, "logs": logs}
