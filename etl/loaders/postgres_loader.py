"""PostgreSQL loader for staging tables, Star Schema upserts, and ops telemetry."""

from __future__ import annotations

import json
from typing import Any, Sequence

import numpy as np
import pandas as pd
from sqlalchemy import text

from etl.utils.db_connector import DatabaseConnector
from etl.utils.logger import get_logger
from etl.validators.rules import QualityIssue

logger = get_logger(__name__)


def _normalize_scalar(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and np.isnan(value):
        return None
    if pd.isna(value):
        return None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return value


def _df_to_records(df: pd.DataFrame, columns: list[str]) -> list[dict[str, Any]]:
    if df.empty:
        return []
    subset = df.copy()
    for col in columns:
        if col not in subset.columns:
            subset[col] = None
    records: list[dict[str, Any]] = []
    for row in subset[columns].to_dict(orient="records"):
        records.append({k: _normalize_scalar(v) for k, v in row.items()})
    return records


class PostgresLoader:
    """Loads staging tables, upserts Star Schema dimensions/facts, and logs ops telemetry."""

    def __init__(self, connector: DatabaseConnector | None = None) -> None:
        self.db = connector or DatabaseConnector()

    # ------------------------------------------------------------------
    # Staging Layer Loads
    # ------------------------------------------------------------------
    def load_staging_sales(self, df: pd.DataFrame, batch_id: str) -> int:
        """Insert cleaned sales records into staging.stg_sales."""
        cols = [
            "order_id",
            "order_line_id",
            "order_date",
            "customer_id",
            "product_id",
            "store_id",
            "region",
            "country",
            "channel",
            "quantity",
            "unit_price",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "currency",
            "payment_method",
            "order_status",
            "source_system",
            "batch_id",
        ]
        work = df.copy()
        work["batch_id"] = batch_id
        records = _df_to_records(work, cols)
        if not records:
            return 0

        sql = """
            INSERT INTO staging.stg_sales (
                order_id, order_line_id, order_date, customer_id, product_id,
                store_id, region, country, channel, quantity, unit_price,
                discount_amount, tax_amount, total_amount, currency,
                payment_method, order_status, source_system, batch_id
            ) VALUES (
                :order_id, :order_line_id, :order_date, :customer_id, :product_id,
                :store_id, :region, :country, :channel, :quantity, :unit_price,
                :discount_amount, :tax_amount, :total_amount, :currency,
                :payment_method, :order_status, :source_system, :batch_id
            )
        """
        with self.db.connection() as conn:
            conn.execute(text(sql), records)
        logger.info("Loaded %d rows into staging.stg_sales (batch=%s)", len(records), batch_id)
        return len(records)

    def load_staging_customers(self, df: pd.DataFrame, batch_id: str) -> int:
        """Insert cleaned customer records into staging.stg_customers."""
        cols = [
            "customer_id",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone",
            "segment",
            "city",
            "state",
            "country",
            "region",
            "postal_code",
            "signup_date",
            "is_active",
            "source_system",
            "batch_id",
        ]
        work = df.copy()
        work["batch_id"] = batch_id
        records = _df_to_records(work, cols)
        if not records:
            return 0

        sql = """
            INSERT INTO staging.stg_customers (
                customer_id, first_name, last_name, full_name, email, phone,
                segment, city, state, country, region, postal_code,
                signup_date, is_active, source_system, batch_id
            ) VALUES (
                :customer_id, :first_name, :last_name, :full_name, :email, :phone,
                :segment, :city, :state, :country, :region, :postal_code,
                :signup_date, :is_active, :source_system, :batch_id
            )
        """
        with self.db.connection() as conn:
            conn.execute(text(sql), records)
        logger.info("Loaded %d rows into staging.stg_customers (batch=%s)", len(records), batch_id)
        return len(records)

    def load_staging_products(self, df: pd.DataFrame, batch_id: str) -> int:
        """Insert cleaned product records into staging.stg_products."""
        cols = [
            "product_id",
            "sku",
            "product_name",
            "category",
            "sub_category",
            "brand",
            "unit_cost",
            "unit_price",
            "currency",
            "is_active",
            "source_system",
            "batch_id",
        ]
        work = df.copy()
        work["batch_id"] = batch_id
        records = _df_to_records(work, cols)
        if not records:
            return 0

        sql = """
            INSERT INTO staging.stg_products (
                product_id, sku, product_name, category, sub_category,
                brand, unit_cost, unit_price, currency, is_active,
                source_system, batch_id
            ) VALUES (
                :product_id, :sku, :product_name, :category, :sub_category,
                :brand, :unit_cost, :unit_price, :currency, :is_active,
                :source_system, :batch_id
            )
        """
        with self.db.connection() as conn:
            conn.execute(text(sql), records)
        logger.info("Loaded %d rows into staging.stg_products (batch=%s)", len(records), batch_id)
        return len(records)

    def mark_staging_processed(self, batch_id: str) -> None:
        """Mark staging rows for batch_id as processed after Star Schema load."""
        with self.db.connection() as conn:
            for table in ("stg_sales", "stg_customers", "stg_products"):
                conn.execute(
                    text(
                        f"UPDATE staging.{table} SET is_processed = TRUE "
                        "WHERE batch_id = :batch_id AND is_processed = FALSE"
                    ),
                    {"batch_id": batch_id},
                )

    # ------------------------------------------------------------------
    # Star Schema Upserts (dw schema)
    # ------------------------------------------------------------------
    def upsert_dim_customers(self, df: pd.DataFrame) -> dict[str, int]:
        """Upsert dw.dim_customers and return {customer_id: customer_key} map."""
        cols = [
            "customer_id",
            "first_name",
            "last_name",
            "full_name",
            "email",
            "phone",
            "segment",
            "city",
            "state",
            "country",
            "region",
            "postal_code",
            "signup_date",
            "is_active",
        ]
        records = _df_to_records(df, cols)
        sql = """
            INSERT INTO dw.dim_customers (
                customer_id, first_name, last_name, full_name, email, phone,
                segment, city, state, country, region, postal_code,
                signup_date, is_active
            ) VALUES (
                :customer_id, :first_name, :last_name, :full_name, :email, :phone,
                :segment, :city, :state, :country, :region, :postal_code,
                :signup_date, :is_active
            )
            ON CONFLICT (customer_id) DO UPDATE SET
                first_name  = EXCLUDED.first_name,
                last_name   = EXCLUDED.last_name,
                full_name   = EXCLUDED.full_name,
                email       = EXCLUDED.email,
                phone       = EXCLUDED.phone,
                segment     = EXCLUDED.segment,
                city        = EXCLUDED.city,
                state       = EXCLUDED.state,
                country     = EXCLUDED.country,
                region      = EXCLUDED.region,
                postal_code = EXCLUDED.postal_code,
                signup_date = EXCLUDED.signup_date,
                is_active   = EXCLUDED.is_active,
                updated_at  = NOW()
        """
        with self.db.connection() as conn:
            if records:
                conn.execute(text(sql), records)
            rows = conn.execute(
                text("SELECT customer_id, customer_key FROM dw.dim_customers")
            ).fetchall()

        key_map = {str(r[0]): int(r[1]) for r in rows}
        logger.info("Upserted %d customers into dw.dim_customers", len(records))
        return key_map

    def upsert_dim_products(self, df: pd.DataFrame) -> dict[str, int]:
        """Upsert dw.dim_products and return {product_id: product_key} map."""
        cols = [
            "product_id",
            "sku",
            "product_name",
            "category",
            "sub_category",
            "brand",
            "unit_cost",
            "unit_price",
            "is_active",
        ]
        records = _df_to_records(df, cols)
        sql = """
            INSERT INTO dw.dim_products (
                product_id, sku, product_name, category, sub_category,
                brand, unit_cost, unit_price, is_active
            ) VALUES (
                :product_id, :sku, :product_name, :category, :sub_category,
                :brand, :unit_cost, :unit_price, :is_active
            )
            ON CONFLICT (product_id) DO UPDATE SET
                sku          = EXCLUDED.sku,
                product_name = EXCLUDED.product_name,
                category     = EXCLUDED.category,
                sub_category = EXCLUDED.sub_category,
                brand        = EXCLUDED.brand,
                unit_cost    = EXCLUDED.unit_cost,
                unit_price   = EXCLUDED.unit_price,
                is_active    = EXCLUDED.is_active,
                updated_at   = NOW()
        """
        with self.db.connection() as conn:
            if records:
                conn.execute(text(sql), records)
            rows = conn.execute(
                text("SELECT product_id, product_key FROM dw.dim_products")
            ).fetchall()

        key_map = {str(r[0]): int(r[1]) for r in rows}
        logger.info("Upserted %d products into dw.dim_products", len(records))
        return key_map

    def upsert_dim_date(self, df: pd.DataFrame) -> int:
        """Insert any missing calendar dates into dw.dim_date."""
        cols = [
            "date_key",
            "full_date",
            "year",
            "quarter",
            "month",
            "month_name",
            "month_short",
            "year_month",
            "week_of_year",
            "day_of_month",
            "day_of_week",
            "day_name",
            "is_weekend",
            "is_holiday",
            "fiscal_year",
            "fiscal_quarter",
        ]
        records = _df_to_records(df, cols)
        if not records:
            return 0

        sql = """
            INSERT INTO dw.dim_date (
                date_key, full_date, year, quarter, month, month_name,
                month_short, year_month, week_of_year, day_of_month,
                day_of_week, day_name, is_weekend, is_holiday,
                fiscal_year, fiscal_quarter
            ) VALUES (
                :date_key, :full_date, :year, :quarter, :month, :month_name,
                :month_short, :year_month, :week_of_year, :day_of_month,
                :day_of_week, :day_name, :is_weekend, :is_holiday,
                :fiscal_year, :fiscal_quarter
            )
            ON CONFLICT (date_key) DO NOTHING
        """
        with self.db.connection() as conn:
            conn.execute(text(sql), records)
        logger.info("Ensured %d calendar date keys in dw.dim_date", len(records))
        return len(records)

    def upsert_fact_sales(self, df: pd.DataFrame) -> int:
        """Upsert sales facts into dw.fact_sales using uq_fact_sales_order_line."""
        cols = [
            "order_id",
            "order_line_id",
            "date_key",
            "customer_key",
            "product_key",
            "region",
            "country",
            "channel",
            "payment_method",
            "order_status",
            "currency",
            "quantity",
            "unit_price",
            "unit_cost",
            "discount_amount",
            "tax_amount",
            "gross_amount",
            "net_amount",
            "cost_amount",
            "profit_amount",
            "batch_id",
        ]
        records = _df_to_records(df, cols)
        if not records:
            return 0

        sql = """
            INSERT INTO dw.fact_sales (
                order_id, order_line_id, date_key, customer_key, product_key,
                region, country, channel, payment_method, order_status, currency,
                quantity, unit_price, unit_cost, discount_amount, tax_amount,
                gross_amount, net_amount, cost_amount, profit_amount, batch_id
            ) VALUES (
                :order_id, :order_line_id, :date_key, :customer_key, :product_key,
                :region, :country, :channel, :payment_method, :order_status, :currency,
                :quantity, :unit_price, :unit_cost, :discount_amount, :tax_amount,
                :gross_amount, :net_amount, :cost_amount, :profit_amount, :batch_id
            )
            ON CONFLICT ON CONSTRAINT uq_fact_sales_order_line DO UPDATE SET
                date_key        = EXCLUDED.date_key,
                customer_key    = EXCLUDED.customer_key,
                product_key     = EXCLUDED.product_key,
                region          = EXCLUDED.region,
                country         = EXCLUDED.country,
                channel         = EXCLUDED.channel,
                payment_method  = EXCLUDED.payment_method,
                order_status    = EXCLUDED.order_status,
                currency        = EXCLUDED.currency,
                quantity        = EXCLUDED.quantity,
                unit_price      = EXCLUDED.unit_price,
                unit_cost       = EXCLUDED.unit_cost,
                discount_amount = EXCLUDED.discount_amount,
                tax_amount      = EXCLUDED.tax_amount,
                gross_amount    = EXCLUDED.gross_amount,
                net_amount      = EXCLUDED.net_amount,
                cost_amount     = EXCLUDED.cost_amount,
                profit_amount   = EXCLUDED.profit_amount,
                batch_id        = EXCLUDED.batch_id
        """
        with self.db.connection() as conn:
            conn.execute(text(sql), records)
        logger.info("Upserted %d rows into dw.fact_sales", len(records))
        return len(records)

    # ------------------------------------------------------------------
    # Operational Telemetry & Data Quality Logging (ops schema)
    # ------------------------------------------------------------------
    def start_pipeline_run(
        self,
        *,
        pipeline_name: str,
        execution_id: str,
        dag_id: str | None = None,
        task_id: str | None = None,
        trigger_type: str = "manual",
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Create an ops.pipeline_runs record in 'running' state and return run_id."""
        sql = """
            INSERT INTO ops.pipeline_runs (
                pipeline_name, dag_id, task_id, execution_id,
                status, trigger_type, metadata
            ) VALUES (
                :pipeline_name, :dag_id, :task_id, :execution_id,
                'running', :trigger_type, CAST(:metadata AS jsonb)
            )
            RETURNING run_id
        """
        with self.db.connection() as conn:
            run_id = conn.execute(
                text(sql),
                {
                    "pipeline_name": pipeline_name,
                    "dag_id": dag_id,
                    "task_id": task_id,
                    "execution_id": execution_id,
                    "trigger_type": trigger_type,
                    "metadata": json.dumps(metadata or {}, default=str),
                },
            ).scalar_one()
        logger.info("Started ops.pipeline_runs run_id=%d (execution_id=%s)", run_id, execution_id)
        return int(run_id)

    def complete_pipeline_run(
        self,
        run_id: int,
        *,
        status: str,
        records_extracted: int,
        records_transformed: int,
        records_loaded: int,
        records_rejected: int,
        duration_seconds: float,
        error_message: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Finalize an ops.pipeline_runs entry with execution counts and status."""
        sql = """
            UPDATE ops.pipeline_runs
            SET status              = :status,
                completed_at        = NOW(),
                duration_seconds    = :duration_seconds,
                records_extracted   = :records_extracted,
                records_transformed = :records_transformed,
                records_loaded      = :records_loaded,
                records_rejected    = :records_rejected,
                error_message       = :error_message,
                metadata            = COALESCE(metadata, '{}'::jsonb) || CAST(:metadata AS jsonb)
            WHERE run_id = :run_id
        """
        with self.db.connection() as conn:
            conn.execute(
                text(sql),
                {
                    "run_id": run_id,
                    "status": status,
                    "duration_seconds": round(duration_seconds, 3),
                    "records_extracted": records_extracted,
                    "records_transformed": records_transformed,
                    "records_loaded": records_loaded,
                    "records_rejected": records_rejected,
                    "error_message": error_message,
                    "metadata": json.dumps(metadata or {}, default=str),
                },
            )
        logger.info("Completed ops.pipeline_runs run_id=%d with status=%s", run_id, status)

    def log_quality_issues(
        self, run_id: int | None, issues: Sequence[QualityIssue]
    ) -> int:
        """Persist QualityIssue results into ops.data_quality_logs."""
        if not issues:
            return 0

        records = [
            {
                "run_id": run_id,
                "schema_name": issue.schema_name,
                "table_name": issue.table_name,
                "rule_name": issue.rule_name,
                "rule_type": issue.rule_type,
                "severity": issue.severity,
                "status": issue.status,
                "records_checked": int(issue.records_checked),
                "records_failed": int(issue.records_failed),
                "failure_rate": float(issue.failure_rate),
                "sample_failures": json.dumps(issue.sample_failures, default=str),
                "details": issue.details,
            }
            for issue in issues
        ]

        sql = """
            INSERT INTO ops.data_quality_logs (
                run_id, schema_name, table_name, rule_name, rule_type,
                severity, status, records_checked, records_failed,
                failure_rate, sample_failures, details
            ) VALUES (
                :run_id, :schema_name, :table_name, :rule_name, :rule_type,
                :severity, :status, :records_checked, :records_failed,
                :failure_rate, CAST(:sample_failures AS jsonb), :details
            )
        """
        with self.db.connection() as conn:
            conn.execute(text(sql), records)
        logger.info("Logged %d quality check records to ops.data_quality_logs", len(records))
        return len(records)
