"""Apache Airflow @daily DAG for the DataPulse AI end-to-end ETL pipeline."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from airflow import DAG
from airflow.operators.python import PythonOperator
from sqlalchemy import text

# Ensure project root is importable when Airflow loads DAGs from /opt/airflow/dags
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.pipeline_runner import run_full_etl
from etl.utils.db_connector import DatabaseConnector
from etl.utils.logger import get_logger

logger = get_logger(__name__)


def log_dag_failure_to_ops(context: dict[str, Any]) -> None:
    """Airflow on_failure_callback persisting task/DAG failure details to ops.pipeline_runs."""
    dag_obj = context.get("dag")
    ti_obj = context.get("ti") or context.get("task_instance")
    dag_run_obj = context.get("dag_run")

    dag_id = getattr(dag_obj, "dag_id", None) or "datapulse_daily_etl"
    task_id = getattr(ti_obj, "task_id", None) or "unknown_task"
    run_id = context.get("run_id") or getattr(dag_run_obj, "run_id", None) or "manual"
    execution_id = f"{dag_id}__{run_id}"
    trigger_type = str(getattr(dag_run_obj, "run_type", "scheduled") or "scheduled")

    exception = context.get("exception")
    error_message = f"[{task_id}] {type(exception).__name__}: {exception}" if exception else f"[{task_id}] Task failed"

    metadata = {
        "airflow_run_id": str(run_id),
        "failed_task_id": str(task_id),
        "try_number": getattr(ti_obj, "try_number", None),
        "log_url": getattr(ti_obj, "log_url", None),
    }

    sql = """
        INSERT INTO ops.pipeline_runs (
            pipeline_name, dag_id, task_id, execution_id,
            status, trigger_type, completed_at, error_message, metadata
        ) VALUES (
            :pipeline_name, :dag_id, :task_id, :execution_id,
            'failed', :trigger_type, NOW(), :error_message, CAST(:metadata AS jsonb)
        )
        ON CONFLICT (execution_id) DO UPDATE SET
            status        = 'failed',
            task_id       = EXCLUDED.task_id,
            completed_at  = NOW(),
            error_message = EXCLUDED.error_message,
            metadata      = COALESCE(ops.pipeline_runs.metadata, '{}'::jsonb) || EXCLUDED.metadata
    """
    try:
        db = DatabaseConnector()
        with db.connection() as conn:
            conn.execute(
                text(sql),
                {
                    "pipeline_name": dag_id,
                    "dag_id": dag_id,
                    "task_id": task_id,
                    "execution_id": execution_id,
                    "trigger_type": trigger_type,
                    "error_message": error_message,
                    "metadata": json.dumps(metadata, default=str),
                },
            )
        logger.error("Logged failure callback to ops.pipeline_runs for execution_id=%s", execution_id)
    except Exception as cb_exc:  # noqa: BLE001
        logger.exception("Failed to log Airflow failure callback to ops.pipeline_runs: %s", cb_exc)


def check_db_connectivity(**_context: Any) -> dict[str, Any]:
    """Verify PostgreSQL connectivity and target schemas before running ETL."""
    db = DatabaseConnector()
    if not db.health_check():
        raise RuntimeError("PostgreSQL health check failed prior to ETL execution")

    with db.connection() as conn:
        schemas = conn.execute(
            text(
                "SELECT schema_name FROM information_schema.schemata "
                "WHERE schema_name IN ('staging', 'dw', 'ops')"
            )
        ).scalars().all()

    missing = {"staging", "dw", "ops"} - set(schemas)
    if missing:
        raise RuntimeError(f"Required warehouse schemas missing: {sorted(missing)}")

    logger.info("PostgreSQL connectivity and schemas verified: %s", sorted(schemas))
    return {"schemas_verified": sorted(schemas)}


def verify_warehouse_load(**_context: Any) -> dict[str, int]:
    """Confirm Star Schema tables contain data after the ETL run."""
    db = DatabaseConnector()
    with db.connection() as conn:
        fact_count = int(conn.execute(text("SELECT COUNT(*) FROM dw.fact_sales")).scalar_one())
        cust_count = int(conn.execute(text("SELECT COUNT(*) FROM dw.dim_customers")).scalar_one())
        prod_count = int(conn.execute(text("SELECT COUNT(*) FROM dw.dim_products")).scalar_one())

    if fact_count <= 0:
        raise RuntimeError("Post-load verification failed: dw.fact_sales has 0 rows")

    counts = {
        "fact_sales_count": fact_count,
        "dim_customers_count": cust_count,
        "dim_products_count": prod_count,
    }
    logger.info("Warehouse load verified: %s", counts)
    return counts


default_args: dict[str, Any] = {
    "owner": "datapulse",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
    "on_failure_callback": log_dag_failure_to_ops,
}

with DAG(
    dag_id="datapulse_daily_etl",
    description="Daily DataPulse AI ETL pipeline loading staging and Star Schema warehouse",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    tags=["datapulse", "etl", "star-schema"],
) as dag:
    check_db_task = PythonOperator(
        task_id="check_db_connectivity",
        python_callable=check_db_connectivity,
    )

    run_etl_task = PythonOperator(
        task_id="run_etl_pipeline",
        python_callable=run_full_etl,
        op_kwargs={"pipeline_name": "datapulse_daily_etl"},
    )

    verify_load_task = PythonOperator(
        task_id="verify_warehouse_load",
        python_callable=verify_warehouse_load,
    )

    check_db_task >> run_etl_task >> verify_load_task
