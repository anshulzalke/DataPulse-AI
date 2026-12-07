"""Comprehensive pytest suite for SQL security guard, NL2SQL, ChartGenerator, RAG, and FastAPI routes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.app.api.v1 import endpoints_nl2sql
from backend.app.core.database import get_db, get_readonly_db
from backend.app.core.security import SQLSecurityError, validate_readonly_sql
from backend.app.main import app
from backend.app.services.chart_generator import ChartGenerator


@pytest.mark.parametrize(
    "valid_sql",
    [
        "SELECT region, net_revenue FROM dw.vw_regional_sales ORDER BY net_revenue DESC",
        "SELECT * FROM dw.vw_monthly_sales LIMIT 12;",
        "SELECT category, profit_margin_pct FROM dw.vw_category_performance",
        "SELECT EXTRACT(YEAR FROM d.full_date) AS yr, SUM(f.net_amount) AS rev FROM dw.fact_sales f JOIN dw.dim_date d ON f.date_key = d.date_key GROUP BY 1",
        "WITH top_cust AS (SELECT customer_key, SUM(net_amount) AS spend FROM dw.fact_sales GROUP BY 1) SELECT c.full_name, t.spend FROM top_cust t JOIN dw.dim_customers c ON t.customer_key = c.customer_key",
        "SELECT product_name FROM dw.dim_products WHERE category = 'Update & Delete Gear'",
        'SELECT region FROM "dw"."dim_customers" LIMIT 10',
    ],
)
def test_security_guard_allows_valid_dw_readonly_queries(valid_sql: str) -> None:
    sanitized = validate_readonly_sql(valid_sql)
    assert sanitized.upper().startswith(("SELECT", "WITH"))
    assert not sanitized.endswith(";")
    assert "LIMIT" in sanitized.upper()


@pytest.mark.parametrize(
    "malicious_sql",
    [
        "",
        "   ",
        "DROP TABLE dw.fact_sales",
        "DELETE FROM dw.fact_sales WHERE sales_key = 1",
        "UPDATE dw.dim_customers SET is_active = FALSE",
        "INSERT INTO dw.dim_products (product_id, product_name, category) VALUES ('X', 'Y', 'Z')",
        "ALTER TABLE dw.fact_sales ADD COLUMN pwned TEXT",
        "TRUNCATE TABLE dw.fact_sales",
        "GRANT ALL PRIVILEGES ON dw.fact_sales TO PUBLIC",
        "REVOKE SELECT ON dw.fact_sales FROM datapulse",
        "CREATE TABLE dw.evil (id INT)",
        "MERGE INTO dw.dim_customers USING dw.dim_products ON true WHEN MATCHED THEN DELETE",
        "COPY dw.fact_sales TO '/tmp/leak.csv'",
        "CALL some_proc()",
        "DO $$ BEGIN RAISE NOTICE 'x'; END $$",
        "SELECT * FROM dw.fact_sales; DROP TABLE dw.dim_customers;",
        "SELECT * FROM dw.fact_sales; INSERT INTO dw.dim_products VALUES ('a','b','c')",
        "SELECT /* hidden */ 1 FROM dw.fact_sales; DELETE FROM dw.fact_sales",
        "SELECT * FROM dw.fact_sales /* unclosed comment",
        "SELECT * FROM dw.fact_sales UNION SELECT * FROM ops.pipeline_runs",
        "SELECT * FROM ops.pipeline_runs",
        "SELECT * FROM ops.document_chunks",
        "SELECT * FROM staging.stg_sales",
        "SELECT * FROM pg_catalog.pg_tables",
        "SELECT * FROM information_schema.columns",
        "SELECT PG_SLEEP(10) FROM dw.fact_sales",
        "SELECT PG_READ_FILE('/etc/passwd') FROM dw.fact_sales",
    ],
)
def test_security_guard_blocks_sqli_and_destructive_queries(malicious_sql: str) -> None:
    with pytest.raises(SQLSecurityError):
        validate_readonly_sql(malicious_sql)


def test_chart_generator_selects_expected_chart_types() -> None:
    gen = ChartGenerator()

    line_cfg = gen.generate(
        [
            {"year_month": "2026-01", "net_revenue": 1000.0},
            {"year_month": "2026-02", "net_revenue": 1250.0},
        ],
        question="Show monthly revenue trend",
    )
    assert line_cfg["chart_type"] == "line"
    assert line_cfg["x_key"] == "year_month"

    pie_cfg = gen.generate(
        [
            {"category": "Electronics", "net_revenue": 5000.0},
            {"category": "Software", "net_revenue": 3000.0},
        ],
        question="Revenue share by category",
    )
    assert pie_cfg["chart_type"] == "pie"

    bar_cfg = gen.generate(
        [
            {"region": "North America", "net_revenue": 8000.0},
            {"region": "Europe", "net_revenue": 4500.0},
        ],
        question="Compare regional sales",
    )
    assert bar_cfg["chart_type"] == "bar"

    kpi_cfg = gen.generate(
        [{"total_orders": 460, "net_revenue": 125000.5}],
        question="Total orders and revenue",
    )
    assert kpi_cfg["chart_type"] == "kpi"


def test_nl2sql_endpoint_executes_and_blocks_unsafe_sql() -> None:
    client = TestClient(app)
    mock_result = MagicMock()
    mock_result.keys.return_value = ["region", "net_revenue", "total_profit"]
    mock_result.fetchall.return_value = [
        ("North America", Decimal("54000.25"), Decimal("18000.10")),
        ("Europe", Decimal("32000.00"), Decimal("11000.00")),
    ]
    mock_db = MagicMock()
    mock_db.execute.return_value = mock_result
    app.dependency_overrides[get_readonly_db] = lambda: mock_db

    try:
        ok_resp = client.post(
            "/api/v1/nl2sql/query",
            json={"question": "Show regional sales revenue"},
        )
        assert ok_resp.status_code == 200
        body = ok_resp.json()
        assert "FROM dw.vw_regional_sales" in body["sql_query"]
        assert len(body["rows"]) == 2
        assert body["chart_config"]["chart_type"] == "bar"
        assert "North America" in body["summary"]

        orig_gen = endpoints_nl2sql.nl2sql_service.generate_sql
        endpoints_nl2sql.nl2sql_service.generate_sql = (
            lambda _q: "SELECT * FROM dw.fact_sales; DROP TABLE dw.fact_sales;"
        )
        try:
            blocked_resp = client.post(
                "/api/v1/nl2sql/query",
                json={"question": "Attempt injection"},
            )
            assert blocked_resp.status_code == 400
            assert "SQL security guard blocked query" in blocked_resp.json()["detail"]
        finally:
            endpoints_nl2sql.nl2sql_service.generate_sql = orig_gen
    finally:
        app.dependency_overrides.clear()


def test_rag_and_monitoring_endpoints() -> None:
    client = TestClient(app)
    now = datetime.now(timezone.utc)

    mock_db = MagicMock()
    mock_db.execute.return_value.fetchall.return_value = [
        (
            "q4_report_abc123",
            "q4_report.txt",
            0,
            "North America revenue grew 18% in Q4 driven by DataPulse Enterprise Suite.",
            json.dumps({"filename": "q4_report.txt", "page_number": 1}),
            0.9123,
        )
    ]
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        ingest_resp = client.post(
            "/api/v1/rag/ingest",
            files={"file": ("q4_report.txt", b"North America revenue grew 18% in Q4.", "text/plain")},
        )
        assert ingest_resp.status_code == 201
        assert ingest_resp.json()["chunks_stored"] >= 1

        query_resp = client.post(
            "/api/v1/rag/query",
            json={"question": "How did North America perform in Q4?", "top_k": 3},
        )
        assert query_resp.status_code == 200
        qbody = query_resp.json()
        assert qbody["citations"][0]["filename"] == "q4_report.txt"
        assert qbody["citations"][0]["page_number"] == 1
        assert "[q4_report.txt, 1]" in qbody["answer"]

        pipe_res = MagicMock()
        pipe_res.keys.return_value = [
            "run_id", "pipeline_name", "dag_id", "task_id", "execution_id",
            "status", "trigger_type", "started_at", "completed_at", "duration_seconds",
            "records_extracted", "records_transformed", "records_loaded",
            "records_rejected", "error_message", "metadata",
        ]
        pipe_res.fetchall.return_value = [
            (
                1, "datapulse_daily_etl", "datapulse_daily_etl", "run_etl_pipeline",
                "exec-1", "partial_success", "scheduled", now, now, Decimal("1.25"),
                620, 572, 460, 48, None, {"quality_scores": {"sales_pct": 92.0}},
            )
        ]
        mock_db.execute.side_effect = [pipe_res]
        p_resp = client.get("/api/v1/monitoring/pipelines")
        assert p_resp.status_code == 200
        assert p_resp.json()["runs"][0]["records_loaded"] == 460
    finally:
        app.dependency_overrides.clear()
