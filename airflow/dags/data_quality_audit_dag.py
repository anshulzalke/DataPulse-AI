"""Apache Airflow @hourly DAG for warehouse freshness and row-count anomaly audits."""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from airflow import DAG
from airflow.operators.python import PythonOperator
from sqlalchemy import text

# Ensure project root is importable when Airflow loads DAGs from /opt/airflow/dags
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.loaders.postgres_loader import PostgresLoader
from etl.utils.db_connector import DatabaseConnector
from etl.utils.logger import get_logger
from etl.validators.rules import QualityIssue

logger = get_logger(__name__)

DEFAULT_MAX_STALE_HOURS = float(os.getenv("WAREHOUSE_FRESHNESS_MAX_HOURS", "26.0"))


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def audit_table_freshness(
    max_stale_hours: float = DEFAULT_MAX_STALE_HOURS,
    db: DatabaseConnector | None = None,
    **_context: Any,
) -> list[dict[str, Any]]:
    """Check MAX timestamp freshness on dw.fact_sales and dw.dim_customers."""
    connector = db or DatabaseConnector()
    now_utc = datetime.now(timezone.utc)
    issues: list[QualityIssue] = []

    table_checks = [
        ("fact_sales", "created_at"),
        ("dim_customers", "updated_at"),
    ]

    with connector.connection() as conn:
        for table_name, ts_col in table_checks:
            row = conn.execute(
                text(f"SELECT COUNT(*) AS cnt, MAX({ts_col}) AS max_ts FROM dw.{table_name}")
            ).fetchone()
            row_count = int(row[0]) if row and row[0] is not None else 0
            latest_ts = _ensure_utc(row[1] if row else None)

            if row_count == 0 or latest_ts is None:
                issues.append(
                    QualityIssue(
                        rule_name=f"{table_name}_freshness_sla",
                        rule_type="freshness",
                        severity="critical",
                        schema_name="dw",
                        table_name=table_name,
                        records_checked=row_count,
                        records_failed=1,
                        failure_rate=1.0,
                        status="failed",
                        details=f"dw.{table_name} is empty or has no {ts_col} timestamp",
                        sample_failures=[{"table": f"dw.{table_name}", "row_count": row_count}],
                    )
                )
                continue

            age_hours = (now_utc - latest_ts).total_seconds() / 3600.0
            if age_hours > max_stale_hours:
                issues.append(
                    QualityIssue(
                        rule_name=f"{table_name}_freshness_sla",
                        rule_type="freshness",
                        severity="warning",
                        schema_name="dw",
                        table_name=table_name,
                        records_checked=row_count,
                        records_failed=1,
                        failure_rate=round(1.0 / max(row_count, 1), 4),
                        status="warned",
                        details=(
                            f"dw.{table_name} is stale: latest {ts_col} is {age_hours:.2f}h old "
                            f"(SLA <= {max_stale_hours:.1f}h)"
                        ),
                        sample_failures=[
                            {
                                "latest_ts": latest_ts.isoformat(),
                                "age_hours": round(age_hours, 2),
                                "sla_hours": max_stale_hours,
                            }
                        ],
                    )
                )
            else:
                issues.append(
                    QualityIssue(
                        rule_name=f"{table_name}_freshness_sla",
                        rule_type="freshness",
                        severity="info",
                        schema_name="dw",
                        table_name=table_name,
                        records_checked=row_count,
                        records_failed=0,
                        failure_rate=0.0,
                        status="passed",
                        details=(
                            f"dw.{table_name} is fresh: latest {ts_col} is {age_hours:.2f}h old "
                            f"(SLA <= {max_stale_hours:.1f}h)"
                        ),
                        sample_failures=[],
                    )
                )

    logger.info("Completed freshness audit across %d warehouse tables", len(issues))
    return [issue.to_dict() for issue in issues]


def audit_row_count_anomalies(
    min_fact_rows: int = 1,
    min_customer_rows: int = 1,
    max_drop_ratio: float = 0.50,
    db: DatabaseConnector | None = None,
    **_context: Any,
) -> list[dict[str, Any]]:
    """Audit row counts, volume drops, and record integrity across fact_sales and dim_customers."""
    connector = db or DatabaseConnector()
    issues: list[QualityIssue] = []

    with connector.connection() as conn:
        fact_count = int(conn.execute(text("SELECT COUNT(*) FROM dw.fact_sales")).scalar_one())
        cust_count = int(conn.execute(text("SELECT COUNT(*) FROM dw.dim_customers")).scalar_one())

        # 1. Minimum population checks
        for table_name, actual, minimum in (
            ("fact_sales", fact_count, min_fact_rows),
            ("dim_customers", cust_count, min_customer_rows),
        ):
            failed = actual < minimum
            issues.append(
                QualityIssue(
                    rule_name=f"{table_name}_min_row_count",
                    rule_type="row_count",
                    severity="critical" if failed else "info",
                    schema_name="dw",
                    table_name=table_name,
                    records_checked=actual,
                    records_failed=1 if failed else 0,
                    failure_rate=1.0 if failed else 0.0,
                    status="failed" if failed else "passed",
                    details=(
                        f"dw.{table_name} row count {actual} is below minimum {minimum}"
                        if failed
                        else f"dw.{table_name} row count check passed ({actual} rows)"
                    ),
                    sample_failures=(
                        [{"actual_rows": actual, "expected_min": minimum}] if failed else []
                    ),
                )
            )

        # 2. Historical load volume drop detection on dw.fact_sales
        recent_runs = conn.execute(
            text(
                "SELECT records_loaded FROM ops.pipeline_runs "
                "WHERE pipeline_name = 'datapulse_daily_etl' "
                "AND status IN ('success', 'partial_success') "
                "ORDER BY started_at DESC LIMIT 8"
            )
        ).scalars().all()

        if len(recent_runs) >= 2:
            latest_loaded = int(recent_runs[0])
            prior_avg = sum(int(x) for x in recent_runs[1:]) / len(recent_runs[1:])
            drop_threshold = prior_avg * (1.0 - max_drop_ratio)
            is_drop = prior_avg > 0 and latest_loaded < drop_threshold
            issues.append(
                QualityIssue(
                    rule_name="fact_sales_volume_drop_anomaly",
                    rule_type="volume_anomaly",
                    severity="warning" if is_drop else "info",
                    schema_name="dw",
                    table_name="fact_sales",
                    records_checked=max(int(round(prior_avg)), 1),
                    records_failed=max(int(round(prior_avg - latest_loaded)), 1) if is_drop else 0,
                    failure_rate=(
                        round(max(prior_avg - latest_loaded, 0.0) / prior_avg, 4)
                        if is_drop and prior_avg > 0
                        else 0.0
                    ),
                    status="warned" if is_drop else "passed",
                    details=(
                        f"Latest ETL loaded {latest_loaded} fact rows vs prior average {prior_avg:.1f}"
                        if is_drop
                        else f"ETL load volume healthy ({latest_loaded} vs prior avg {prior_avg:.1f})"
                    ),
                    sample_failures=(
                        [
                            {
                                "latest_loaded": latest_loaded,
                                "prior_avg_loaded": round(prior_avg, 2),
                                "max_drop_ratio": max_drop_ratio,
                            }
                        ]
                        if is_drop
                        else []
                    ),
                )
            )

        # 3. Financial/measure anomaly scan on dw.fact_sales
        bad_facts = int(
            conn.execute(
                text(
                    "SELECT COUNT(*) FROM dw.fact_sales "
                    "WHERE quantity <= 0 OR net_amount < 0 OR profit_amount IS NULL"
                )
            ).scalar_one()
        )
        issues.append(
            QualityIssue(
                rule_name="fact_sales_measure_integrity",
                rule_type="business_rule",
                severity="error" if bad_facts > 0 else "info",
                schema_name="dw",
                table_name="fact_sales",
                records_checked=fact_count,
                records_failed=bad_facts,
                failure_rate=round(bad_facts / max(fact_count, 1), 4) if fact_count > 0 else 0.0,
                status="failed" if bad_facts > 0 else "passed",
                details=(
                    f"Detected {bad_facts} anomalous measure rows in dw.fact_sales"
                    if bad_facts > 0
                    else f"All {fact_count} dw.fact_sales rows passed measure integrity audit"
                ),
                sample_failures=(
                    [{"anomalous_fact_rows": bad_facts, "total_fact_rows": fact_count}]
                    if bad_facts > 0
                    else []
                ),
            )
        )

        # 4. Customer dimension integrity scan on dw.dim_customers
        bad_customers = int(
            conn.execute(
                text(
                    "SELECT COUNT(*) FROM dw.dim_customers "
                    "WHERE full_name IS NULL OR TRIM(full_name) = '' "
                    "OR email IS NULL OR email NOT LIKE '%@%.%'"
                )
            ).scalar_one()
        )
        issues.append(
            QualityIssue(
                rule_name="dim_customers_integrity_audit",
                rule_type="business_rule",
                severity="error" if bad_customers > 0 else "info",
                schema_name="dw",
                table_name="dim_customers",
                records_checked=cust_count,
                records_failed=bad_customers,
                failure_rate=round(bad_customers / max(cust_count, 1), 4) if cust_count > 0 else 0.0,
                status="failed" if bad_customers > 0 else "passed",
                details=(
                    f"Detected {bad_customers} invalid customer rows in dw.dim_customers"
                    if bad_customers > 0
                    else f"All {cust_count} dw.dim_customers rows passed integrity audit"
                ),
                sample_failures=(
                    [{"invalid_customer_rows": bad_customers, "total_customer_rows": cust_count}]
                    if bad_customers > 0
                    else []
                ),
            )
        )

    logger.info("Completed row-count and integrity audit (%d checks)", len(issues))
    return [issue.to_dict() for issue in issues]


def persist_quality_audit_logs(
    audit_issues: list[dict[str, Any]] | None = None,
    db: DatabaseConnector | None = None,
    **context: Any,
) -> dict[str, Any]:
    """Persist freshness and anomaly audit alerts into ops.data_quality_logs."""
    start_ts = time.perf_counter()
    connector = db or DatabaseConnector()
    loader = PostgresLoader(connector)

    collected_dicts: list[dict[str, Any]] = list(audit_issues or [])
    ti = context.get("ti") or context.get("task_instance")
    if ti is not None and not collected_dicts:
        for task_id in ("audit_table_freshness", "audit_row_count_anomalies"):
            pulled = ti.xcom_pull(task_ids=task_id) or []
            collected_dicts.extend(pulled)

    issues = [QualityIssue(**item) for item in collected_dicts]

    dag_obj = context.get("dag")
    dag_run_obj = context.get("dag_run")
    dag_id = getattr(dag_obj, "dag_id", None) or "datapulse_quality_audit"
    run_id_str = context.get("run_id") or getattr(dag_run_obj, "run_id", None)
    execution_id = (
        f"{dag_id}__{run_id_str}"
        if run_id_str
        else f"{dag_id}__{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    )
    trigger_type = str(getattr(dag_run_obj, "run_type", "scheduled") or "scheduled")

    ops_run_id = loader.start_pipeline_run(
        pipeline_name="datapulse_quality_audit",
        dag_id=dag_id,
        task_id="persist_quality_audit_logs",
        execution_id=execution_id,
        trigger_type=trigger_type,
        metadata={"audit_checks": len(issues)},
    )

    logged_count = loader.log_quality_issues(ops_run_id, issues)
    alerts = [issue for issue in issues if issue.status in ("failed", "warned")]

    for alert in alerts:
        if alert.status == "failed":
            logger.error("QUALITY ALERT [FAILED] %s.%s - %s", alert.schema_name, alert.table_name, alert.details)
        else:
            logger.warning("QUALITY ALERT [WARNED] %s.%s - %s", alert.schema_name, alert.table_name, alert.details)

    duration = time.perf_counter() - start_ts
    final_status = "partial_success" if alerts else "success"
    loader.complete_pipeline_run(
        ops_run_id,
        status=final_status,
        records_extracted=sum(i.records_checked for i in issues),
        records_transformed=len(issues),
        records_loaded=logged_count,
        records_rejected=len(alerts),
        duration_seconds=duration,
        metadata={"alerts_triggered": len(alerts)},
    )

    summary = {
        "ops_run_id": ops_run_id,
        "checks_logged": logged_count,
        "alerts_triggered": len(alerts),
        "status": final_status,
    }
    logger.info("Persisted hourly quality audit logs: %s", summary)
    return summary


default_args: dict[str, Any] = {
    "owner": "datapulse",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="datapulse_quality_audit",
    description="Hourly DataPulse AI warehouse freshness and row-count anomaly audit",
    default_args=default_args,
    start_date=datetime(2026, 1, 1),
    schedule="@hourly",
    catchup=False,
    max_active_runs=1,
    tags=["datapulse", "data-quality", "monitoring"],
) as dag:
    freshness_task = PythonOperator(
        task_id="audit_table_freshness",
        python_callable=audit_table_freshness,
    )

    row_count_task = PythonOperator(
        task_id="audit_row_count_anomalies",
        python_callable=audit_row_count_anomalies,
    )

    persist_logs_task = PythonOperator(
        task_id="persist_quality_audit_logs",
        python_callable=persist_quality_audit_logs,
    )

    [freshness_task, row_count_task] >> persist_logs_task
