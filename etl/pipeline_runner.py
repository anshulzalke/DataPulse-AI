"""End-to-end DataPulse AI ETL Pipeline Runner."""

from __future__ import annotations

import argparse
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from etl.config import ETLConfig, get_config
from etl.extractors import APIExtractor, CSVExtractor, JSONExtractor
from etl.loaders import PostgresLoader
from etl.transformers import DataCleaner, WarehouseTransformer
from etl.utils.db_connector import DatabaseConnector
from etl.utils.logger import get_logger
from etl.validators import DataQualityEngine, QualityIssue

logger = get_logger(__name__)


class ETLPipelineRunner:
    """Coordinates extract, quality validation, cleaning, transformation, and warehouse load."""

    def __init__(
        self,
        config: ETLConfig | None = None,
        connector: DatabaseConnector | None = None,
    ) -> None:
        self.config = config or get_config()
        self.connector = connector or DatabaseConnector(self.config.sqlalchemy_url)
        self.quality_engine = DataQualityEngine(
            processed_dir=self.config.processed_data_dir,
            max_discount_pct=self.config.max_discount_pct,
        )
        self.cleaner = DataCleaner()
        self.transformer = WarehouseTransformer()
        self.loader = PostgresLoader(self.connector)

    def run(
        self,
        *,
        sales_path: str | Path | None = None,
        customers_path: str | Path | None = None,
        pipeline_name: str = "datapulse_daily_etl",
        dag_id: str | None = None,
        task_id: str | None = None,
        execution_id: str | None = None,
        trigger_type: str = "manual",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Execute the full ETL pipeline and return run telemetry."""
        start_time = time.perf_counter()
        batch_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
        exec_id = execution_id or f"{pipeline_name}-{batch_id}"

        run_id: int | None = None
        if not dry_run:
            run_id = self.loader.start_pipeline_run(
                pipeline_name=pipeline_name,
                dag_id=dag_id,
                task_id=task_id,
                execution_id=exec_id,
                trigger_type=trigger_type,
                metadata={"batch_id": batch_id},
            )

        records_extracted = 0
        records_transformed = 0
        records_loaded = 0
        records_rejected = 0

        try:
            # 1. Extract
            sales_raw = CSVExtractor(sales_path or self.config.sales_csv_path).extract(batch_id)
            customers_raw = JSONExtractor(
                customers_path or self.config.customers_json_path
            ).extract(batch_id)
            products_raw = APIExtractor(
                api_url=self.config.product_api_url,
                timeout_seconds=self.config.api_timeout_seconds,
                use_mock_fallback=True,
            ).extract(batch_id)

            records_extracted = len(sales_raw) + len(customers_raw) + len(products_raw)

            # 2. Validate & Quarantine
            sales_clean_raw, sales_quarantined, sales_issues, sales_score = (
                self.quality_engine.validate_sales(sales_raw, save_quarantine=True, batch_id=batch_id)
            )
            cust_clean_raw, cust_quarantined, cust_issues, cust_score = (
                self.quality_engine.validate_customers(
                    customers_raw, save_quarantine=True, batch_id=batch_id
                )
            )
            prod_clean_raw, prod_quarantined, prod_issues, prod_score = (
                self.quality_engine.validate_products(
                    products_raw, save_quarantine=True, batch_id=batch_id
                )
            )

            all_issues: list[QualityIssue] = sales_issues + cust_issues + prod_issues
            records_rejected = (
                len(sales_quarantined) + len(cust_quarantined) + len(prod_quarantined)
            )

            # 3. Clean & Standardize
            sales_clean = self.cleaner.clean_sales(sales_clean_raw)
            customers_clean = self.cleaner.clean_customers(cust_clean_raw)
            products_clean = self.cleaner.clean_products(prod_clean_raw)
            records_transformed = len(sales_clean) + len(customers_clean) + len(products_clean)

            # 4. Prepare Dimensions
            dim_customers_df = self.transformer.prepare_dim_customers(customers_clean)
            dim_products_df = self.transformer.prepare_dim_products(products_clean)
            dim_date_df = self.transformer.prepare_dim_date(sales_clean)

            product_cost_map = {
                str(row["product_id"]): float(row["unit_cost"])
                for _, row in dim_products_df.iterrows()
            }

            if dry_run:
                customer_key_map = {
                    str(cid): idx + 1
                    for idx, cid in enumerate(dim_customers_df["customer_id"].tolist())
                }
                product_key_map = {
                    str(pid): idx + 1
                    for idx, pid in enumerate(dim_products_df["product_id"].tolist())
                }
                fact_sales_df = self.transformer.prepare_fact_sales(
                    sales_clean,
                    customer_key_map=customer_key_map,
                    product_key_map=product_key_map,
                    product_cost_map=product_cost_map,
                    batch_id=batch_id,
                )
                records_loaded = len(fact_sales_df)
            else:
                # 5. Load Staging
                self.loader.load_staging_customers(customers_clean, batch_id)
                self.loader.load_staging_products(products_clean, batch_id)
                self.loader.load_staging_sales(sales_clean, batch_id)

                # 6. Upsert Star Schema Dimensions & Facts
                customer_key_map = self.loader.upsert_dim_customers(dim_customers_df)
                product_key_map = self.loader.upsert_dim_products(dim_products_df)
                self.loader.upsert_dim_date(dim_date_df)

                fact_sales_df = self.transformer.prepare_fact_sales(
                    sales_clean,
                    customer_key_map=customer_key_map,
                    product_key_map=product_key_map,
                    product_cost_map=product_cost_map,
                    batch_id=batch_id,
                )
                facts_loaded = self.loader.upsert_fact_sales(fact_sales_df)
                self.loader.mark_staging_processed(batch_id)

                # 7. Log Quality Issues & Complete Pipeline Run
                self.loader.log_quality_issues(run_id, all_issues)
                records_loaded = facts_loaded

            duration = time.perf_counter() - start_time
            status = "partial_success" if records_rejected > 0 else "success"
            summary = {
                "batch_id": batch_id,
                "run_id": run_id,
                "execution_id": exec_id,
                "status": status,
                "dry_run": dry_run,
                "duration_seconds": round(duration, 3),
                "records_extracted": records_extracted,
                "records_transformed": records_transformed,
                "records_loaded": records_loaded,
                "records_rejected": records_rejected,
                "quality_scores": {
                    "sales_pct": sales_score,
                    "customers_pct": cust_score,
                    "products_pct": prod_score,
                },
            }

            if not dry_run and run_id is not None:
                self.loader.complete_pipeline_run(
                    run_id,
                    status=status,
                    records_extracted=records_extracted,
                    records_transformed=records_transformed,
                    records_loaded=records_loaded,
                    records_rejected=records_rejected,
                    duration_seconds=duration,
                    metadata={"quality_scores": summary["quality_scores"]},
                )

            logger.info("ETL Pipeline completed: %s", summary)
            return summary

        except Exception as exc:
            duration = time.perf_counter() - start_time
            logger.exception("ETL Pipeline failed: %s", exc)
            if not dry_run and run_id is not None:
                self.loader.complete_pipeline_run(
                    run_id,
                    status="failed",
                    records_extracted=records_extracted,
                    records_transformed=records_transformed,
                    records_loaded=records_loaded,
                    records_rejected=records_rejected,
                    duration_seconds=duration,
                    error_message=str(exc),
                )
            raise


def run_pipeline(**kwargs: Any) -> dict[str, Any]:
    """Functional entrypoint suitable for Airflow PythonOperator or CLI calls."""
    runner = ETLPipelineRunner()
    return runner.run(**kwargs)


def run_full_etl(
    *,
    sales_path: str | Path | None = None,
    customers_path: str | Path | None = None,
    pipeline_name: str = "datapulse_daily_etl",
    dag_id: str | None = None,
    task_id: str | None = None,
    execution_id: str | None = None,
    trigger_type: str = "scheduled",
    dry_run: bool = False,
    **airflow_context: Any,
) -> dict[str, Any]:
    """Airflow-friendly entrypoint executing the full DataPulse AI ETL pipeline.

    Extracts dag_id, task_id, and execution_id from Airflow context if provided
    via PythonOperator while remaining directly callable with explicit keyword args.
    """
    dag_obj = airflow_context.get("dag")
    ti_obj = airflow_context.get("ti") or airflow_context.get("task_instance")
    dag_run_obj = airflow_context.get("dag_run")

    resolved_dag_id = dag_id or (getattr(dag_obj, "dag_id", None) if dag_obj else None)
    resolved_task_id = task_id or (getattr(ti_obj, "task_id", None) if ti_obj else None)
    resolved_exec_id = (
        execution_id
        or airflow_context.get("run_id")
        or (getattr(dag_run_obj, "run_id", None) if dag_run_obj else None)
    )
    if resolved_exec_id and resolved_task_id and execution_id is None:
        resolved_exec_id = f"{resolved_dag_id or pipeline_name}__{resolved_exec_id}"

    resolved_trigger = trigger_type
    if dag_run_obj is not None and getattr(dag_run_obj, "run_type", None):
        resolved_trigger = str(dag_run_obj.run_type)

    runner = ETLPipelineRunner()
    return runner.run(
        sales_path=sales_path,
        customers_path=customers_path,
        pipeline_name=pipeline_name,
        dag_id=resolved_dag_id,
        task_id=resolved_task_id,
        execution_id=resolved_exec_id,
        trigger_type=resolved_trigger,
        dry_run=dry_run,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the DataPulse AI ETL pipeline.")
    parser.add_argument("--sales-path", type=str, default=None, help="Override path to sales CSV")
    parser.add_argument(
        "--customers-path", type=str, default=None, help="Override path to customers JSON"
    )
    parser.add_argument("--pipeline-name", type=str, default="datapulse_daily_etl")
    parser.add_argument("--trigger-type", type=str, default="manual")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run extraction, validation, and transformation without writing to PostgreSQL",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    result = run_pipeline(
        sales_path=args.sales_path,
        customers_path=args.customers_path,
        pipeline_name=args.pipeline_name,
        trigger_type=args.trigger_type,
        dry_run=args.dry_run,
    )
    print(result)
