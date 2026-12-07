"""Unit tests for Apache Airflow DAG definitions, failure callbacks, and audit tasks."""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from etl.pipeline_runner import run_full_etl

DAGS_DIR = Path(__file__).resolve().parents[2] / "airflow" / "dags"


def _install_airflow_stubs() -> None:
    """Install minimal Airflow stubs when apache-airflow is not installed locally."""
    if "airflow.operators.python" in sys.modules:
        return

    class _StubDAG:
        def __init__(self, **kwargs):
            self.dag_id = kwargs.get("dag_id")
            self.schedule = kwargs.get("schedule")
            self.default_args = kwargs.get("default_args", {})
            self.tasks = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class _StubPythonOperator:
        def __init__(self, **kwargs):
            self.task_id = kwargs.get("task_id")
            self.python_callable = kwargs.get("python_callable")
            self.op_kwargs = kwargs.get("op_kwargs", {})
            self.upstream_tasks = []
            self.downstream_tasks = []

        def __rshift__(self, other):
            if isinstance(other, list):
                for item in other:
                    self.downstream_tasks.append(item.task_id)
                    item.upstream_tasks.append(self.task_id)
            else:
                self.downstream_tasks.append(other.task_id)
                other.upstream_tasks.append(self.task_id)
            return other

        def __rrshift__(self, other):
            if isinstance(other, list):
                for item in other:
                    item >> self
            return self

    airflow_mod = types.ModuleType("airflow")
    airflow_mod.DAG = _StubDAG  # type: ignore[attr-defined]
    operators_mod = types.ModuleType("airflow.operators")
    python_mod = types.ModuleType("airflow.operators.python")
    python_mod.PythonOperator = _StubPythonOperator  # type: ignore[attr-defined]

    sys.modules["airflow"] = airflow_mod
    sys.modules["airflow.operators"] = operators_mod
    sys.modules["airflow.operators.python"] = python_mod


def _load_dag_module(filename: str, module_name: str):
    _install_airflow_stubs()
    spec = importlib.util.spec_from_file_location(module_name, DAGS_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAirflowDAGs(unittest.TestCase):
    """Verify DAG schedules, retries, callbacks, and quality audit behavior."""

    def test_datapulse_etl_dag_definition_and_failure_callback(self) -> None:
        mod = _load_dag_module("datapulse_etl_dag.py", "datapulse_etl_dag_test")
        self.assertEqual(mod.dag.dag_id, "datapulse_daily_etl")
        self.assertEqual(mod.dag.schedule, "@daily")
        self.assertEqual(mod.dag.default_args["retries"], 3)
        self.assertIs(mod.dag.default_args["on_failure_callback"], mod.log_dag_failure_to_ops)
        self.assertIs(mod.run_etl_task.python_callable, run_full_etl)
        self.assertEqual(mod.check_db_task.downstream_tasks, ["run_etl_pipeline"])
        self.assertEqual(mod.run_etl_task.downstream_tasks, ["verify_warehouse_load"])

        mock_conn = MagicMock()
        mock_db = MagicMock()
        mock_db.connection.return_value.__enter__.return_value = mock_conn
        mock_db.connection.return_value.__exit__.return_value = False

        context = {
            "dag": SimpleNamespace(dag_id="datapulse_daily_etl"),
            "ti": SimpleNamespace(task_id="run_etl_pipeline", try_number=2, log_url="http://localhost:8080/log"),
            "dag_run": SimpleNamespace(run_id="scheduled__2026-12-07", run_type="scheduled"),
            "exception": RuntimeError("boom"),
        }
        with patch.object(mod, "DatabaseConnector", return_value=mock_db):
            mod.log_dag_failure_to_ops(context)

        self.assertEqual(mock_conn.execute.call_count, 1)
        params = mock_conn.execute.call_args[0][1]
        self.assertEqual(params["dag_id"], "datapulse_daily_etl")
        self.assertEqual(params["task_id"], "run_etl_pipeline")
        self.assertIn("RuntimeError: boom", params["error_message"])

    def test_run_full_etl_accepts_airflow_context_dry_run(self) -> None:
        result = run_full_etl(
            dry_run=True,
            dag=SimpleNamespace(dag_id="datapulse_daily_etl"),
            ti=SimpleNamespace(task_id="run_etl_pipeline"),
            dag_run=SimpleNamespace(run_id="manual__test", run_type="manual"),
        )
        self.assertEqual(result["status"], "partial_success")
        self.assertEqual(result["records_loaded"], 460)
        self.assertEqual(result["execution_id"], "datapulse_daily_etl__manual__test")

    def test_quality_audit_dag_freshness_and_anomalies(self) -> None:
        mod = _load_dag_module("data_quality_audit_dag.py", "data_quality_audit_dag_test")
        self.assertEqual(mod.dag.dag_id, "datapulse_quality_audit")
        self.assertEqual(mod.dag.schedule, "@hourly")
        self.assertEqual(mod.freshness_task.downstream_tasks, ["persist_quality_audit_logs"])
        self.assertEqual(mod.row_count_task.downstream_tasks, ["persist_quality_audit_logs"])

        stale_ts = datetime.now(timezone.utc) - timedelta(hours=40)
        fresh_ts = datetime.now(timezone.utc) - timedelta(hours=2)

        mock_conn = MagicMock()
        mock_conn.execute.side_effect = [
            MagicMock(fetchone=MagicMock(return_value=(460, stale_ts))),  # dw.fact_sales stale
            MagicMock(fetchone=MagicMock(return_value=(92, fresh_ts))),   # dw.dim_customers fresh
        ]
        mock_db = MagicMock()
        mock_db.connection.return_value.__enter__.return_value = mock_conn
        mock_db.connection.return_value.__exit__.return_value = False

        freshness_issues = mod.audit_table_freshness(max_stale_hours=26.0, db=mock_db)
        self.assertEqual(len(freshness_issues), 2)
        self.assertEqual(freshness_issues[0]["status"], "warned")
        self.assertEqual(freshness_issues[1]["status"], "passed")

        # Row-count & volume drop anomaly simulation
        mock_conn_rc = MagicMock()
        mock_conn_rc.execute.side_effect = [
            MagicMock(scalar_one=MagicMock(return_value=100)),  # fact_sales count
            MagicMock(scalar_one=MagicMock(return_value=92)),   # dim_customers count
            MagicMock(scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[100, 450, 460])))),
            MagicMock(scalar_one=MagicMock(return_value=2)),    # bad facts
            MagicMock(scalar_one=MagicMock(return_value=0)),    # bad customers
        ]
        mock_db_rc = MagicMock()
        mock_db_rc.connection.return_value.__enter__.return_value = mock_conn_rc
        mock_db_rc.connection.return_value.__exit__.return_value = False

        anomaly_issues = mod.audit_row_count_anomalies(db=mock_db_rc)
        statuses = {item["rule_name"]: item["status"] for item in anomaly_issues}
        self.assertEqual(statuses["fact_sales_volume_drop_anomaly"], "warned")
        self.assertEqual(statuses["fact_sales_measure_integrity"], "failed")
        self.assertEqual(statuses["dim_customers_integrity_audit"], "passed")

        # Persist logs to ops.data_quality_logs
        mock_loader = MagicMock()
        mock_loader.start_pipeline_run.return_value = 99
        mock_loader.log_quality_issues.return_value = len(freshness_issues) + len(anomaly_issues)

        mock_ti = MagicMock()
        mock_ti.xcom_pull.side_effect = [freshness_issues, anomaly_issues]

        with patch.object(mod, "PostgresLoader", return_value=mock_loader):
            summary = mod.persist_quality_audit_logs(db=mock_db_rc, ti=mock_ti)

        self.assertEqual(summary["ops_run_id"], 99)
        self.assertEqual(summary["alerts_triggered"], 3)
        self.assertEqual(summary["status"], "partial_success")
        mock_loader.log_quality_issues.assert_called_once()


if __name__ == "__main__":
    unittest.main()
