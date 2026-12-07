"""Comprehensive pytest suite for the DataPulse AI Data Quality Engine and ETL pipeline."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import requests

from etl.extractors import APIExtractor, CSVExtractor, JSONExtractor
from etl.loaders import PostgresLoader
from etl.transformers import DataCleaner, WarehouseTransformer
from etl.validators import DataQualityEngine


def _make_sales_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "order_id": "ORD-10001",
        "order_line_id": "LINE-1",
        "order_date": "2026-06-15",
        "customer_id": "CUST-0001",
        "product_id": "PROD-001",
        "region": "North America",
        "country": "United States",
        "channel": "Online",
        "quantity": "2",
        "unit_price": "150.00",
        "discount_pct": "10.00",
        "discount_amount": "30.00",
        "tax_amount": "21.60",
        "total_amount": "291.60",
    }
    base.update(overrides)
    return base


def test_duplicate_detection_quarantines_subsequent_duplicates(tmp_path: Path) -> None:
    df = pd.DataFrame(
        [
            _make_sales_row(order_id="ORD-1", order_line_id="LINE-1"),
            _make_sales_row(order_id="ORD-1", order_line_id="LINE-1"),  # duplicate
            _make_sales_row(order_id="ORD-2", order_line_id="LINE-1"),
            _make_sales_row(order_id="ORD-2", order_line_id="LINE-1"),  # duplicate
        ]
    )
    engine = DataQualityEngine(processed_dir=tmp_path)
    clean_df, quarantined_df, issues, score = engine.validate_sales(
        df, save_quarantine=True, batch_id="dup"
    )

    assert len(clean_df) == 2
    assert len(quarantined_df) == 2
    assert score == pytest.approx(50.0)
    assert all("unique_order_id_line" in r for r in quarantined_df["quarantine_reasons"])

    dup_issue = next(i for i in issues if i.rule_name == "unique_order_id_line")
    assert dup_issue.records_failed == 2
    assert dup_issue.status == "failed"
    assert (tmp_path / "quarantined_sales_dup.csv").exists()


@pytest.mark.parametrize(
    "field,bad_value,expected_rule",
    [
        ("order_id", None, "order_id_not_null"),
        ("order_id", "", "order_id_not_null"),
        ("customer_id", "   ", "customer_id_not_null"),
        ("product_id", None, "product_id_not_null"),
        ("unit_price", "", "unit_price_not_null"),
        ("quantity", None, "quantity_not_null"),
    ],
)
def test_null_and_blank_checks_quarantine_missing_fields(
    tmp_path: Path, field: str, bad_value: object, expected_rule: str
) -> None:
    bad_row = _make_sales_row(order_id="ORD-BAD")
    bad_row[field] = bad_value
    df = pd.DataFrame(
        [
            _make_sales_row(order_id="ORD-VALID"),
            bad_row,
        ]
    )
    engine = DataQualityEngine(processed_dir=tmp_path)
    clean_df, quarantined_df, issues, score = engine.validate_sales(df, save_quarantine=False)

    assert len(clean_df) == 1
    assert len(quarantined_df) == 1
    assert score == pytest.approx(50.0)
    assert expected_rule in quarantined_df.iloc[0]["quarantine_reasons"]
    matching = next(i for i in issues if i.rule_name == expected_rule)
    assert matching.records_failed == 1


@pytest.mark.parametrize(
    "overrides,expected_rule",
    [
        ({"quantity": "-3"}, "quantity_positive"),
        ({"quantity": "0"}, "quantity_positive"),
        ({"unit_price": "-10.00"}, "unit_price_positive"),
        ({"discount_pct": "65.00", "discount_amount": "195.00"}, "discount_within_threshold"),
        ({"discount_pct": "", "discount_amount": "180.00"}, "discount_within_threshold"),
        ({"order_date": "2026-13-45"}, "order_date_valid_date"),
        ({"order_date": "not-a-date"}, "order_date_valid_date"),
        ({"quantity": "abc"}, "quantity_valid_numeric"),
        ({"unit_price": "nan_str"}, "unit_price_valid_numeric"),
    ],
)
def test_business_rule_and_type_quarantine(
    tmp_path: Path, overrides: dict[str, object], expected_rule: str
) -> None:
    df = pd.DataFrame(
        [
            _make_sales_row(order_id="ORD-GOOD-1"),
            _make_sales_row(order_id="ORD-GOOD-2"),
            _make_sales_row(order_id="ORD-BAD-1", **overrides),
        ]
    )
    engine = DataQualityEngine(processed_dir=tmp_path, max_discount_pct=0.50)
    clean_df, quarantined_df, issues, score = engine.validate_sales(df, save_quarantine=True, batch_id="br")

    assert len(clean_df) == 2
    assert len(quarantined_df) == 1
    assert score == pytest.approx(66.67, abs=0.01)
    assert expected_rule in quarantined_df.iloc[0]["quarantine_reasons"]
    assert "quarantined_at" in quarantined_df.columns
    assert (tmp_path / "quarantined_sales_br.csv").exists()

    rule_issue = next(i for i in issues if i.rule_name == expected_rule)
    assert rule_issue.records_failed == 1
    assert rule_issue.status == "failed"


def test_quality_score_math_edge_cases(tmp_path: Path) -> None:
    engine = DataQualityEngine(processed_dir=tmp_path)

    # Empty dataset -> 100.0%
    empty_df = pd.DataFrame(columns=list(_make_sales_row().keys()))
    clean_e, quar_e, _, score_e = engine.validate_sales(empty_df, save_quarantine=False)
    assert clean_e.empty
    assert quar_e.empty
    assert score_e == pytest.approx(100.0)

    # All clean -> 100.0%
    clean_only = pd.DataFrame([_make_sales_row(order_id=f"ORD-{i}") for i in range(5)])
    c_df, q_df, _, score_c = engine.validate_sales(clean_only, save_quarantine=False)
    assert len(c_df) == 5
    assert len(q_df) == 0
    assert score_c == pytest.approx(100.0)

    # 3 clean + 2 dirty -> 60.0%
    mixed = pd.DataFrame(
        [
            _make_sales_row(order_id="ORD-1"),
            _make_sales_row(order_id="ORD-2"),
            _make_sales_row(order_id="ORD-3"),
            _make_sales_row(order_id="ORD-4", quantity="-1"),
            _make_sales_row(order_id="ORD-5", unit_price=None),
        ]
    )
    mc_df, mq_df, _, score_m = engine.validate_sales(mixed, save_quarantine=False)
    assert len(mc_df) == 3
    assert len(mq_df) == 2
    assert score_m == pytest.approx(60.0)


def test_sample_raw_datasets_quarantine_expected_anomalies(tmp_path: Path) -> None:
    sales_raw = CSVExtractor().extract(batch_id="sample")
    customers_raw = JSONExtractor().extract(batch_id="sample")
    assert len(sales_raw) == 500
    assert len(customers_raw) == 100

    engine = DataQualityEngine(processed_dir=tmp_path, max_discount_pct=0.50)

    clean_s, quar_s, s_issues, s_score = engine.validate_sales(sales_raw, save_quarantine=True, batch_id="s1")
    assert len(clean_s) == 460
    assert len(quar_s) == 40
    assert s_score == pytest.approx(92.0)

    s_counts = {i.rule_name: i.records_failed for i in s_issues}
    assert s_counts["unique_order_id_line"] == 8
    assert s_counts["unit_price_not_null"] == 8
    assert s_counts["quantity_positive"] == 8
    assert s_counts["discount_within_threshold"] == 8
    assert s_counts["order_date_valid_date"] == 8

    clean_c, quar_c, c_issues, c_score = engine.validate_customers(
        customers_raw, save_quarantine=True, batch_id="c1"
    )
    assert len(clean_c) == 92
    assert len(quar_c) == 8
    assert c_score == pytest.approx(92.0)

    c_counts = {i.rule_name: i.records_failed for i in c_issues}
    assert c_counts["unique_customer_id"] == 2
    assert c_counts["email_valid_format"] == 3
    assert c_counts["full_name_not_null"] == 2
    assert c_counts["signup_date_valid_date"] == 1


def test_api_extractor_mock_fallback_and_star_schema_transforms(tmp_path: Path) -> None:
    extractor = APIExtractor(api_url="http://localhost:9999/products", use_mock_fallback=True)
    with patch(
        "etl.extractors.api_extractor.requests.get",
        side_effect=requests.ConnectionError("unreachable"),
    ):
        products_df = extractor.extract(batch_id="api-test")

    assert len(products_df) == 20
    assert (products_df["source_system"] == "api_mock_fallback").all()

    cleaner = DataCleaner()
    cleaned_sales = cleaner.clean_sales(pd.DataFrame([_make_sales_row()]))
    transformer = WarehouseTransformer()

    dim_date = transformer.prepare_dim_date(cleaned_sales)
    assert int(dim_date.iloc[0]["date_key"]) == 20260615

    fact = transformer.prepare_fact_sales(
        cleaned_sales,
        customer_key_map={"CUST-0001": 10},
        product_key_map={"PROD-001": 20},
        product_cost_map={"PROD-001": 90.0},
        batch_id="b1",
    )
    assert len(fact) == 1
    assert float(fact.iloc[0]["gross_amount"]) == pytest.approx(300.0)
    assert float(fact.iloc[0]["net_amount"]) == pytest.approx(270.0)
    assert float(fact.iloc[0]["cost_amount"]) == pytest.approx(180.0)
    assert float(fact.iloc[0]["profit_amount"]) == pytest.approx(90.0)

    # Verify PostgresLoader ops telemetry
    mock_conn = MagicMock()
    mock_conn.execute.return_value.scalar_one.return_value = 7
    mock_db = MagicMock()
    mock_db.connection.return_value.__enter__.return_value = mock_conn
    mock_db.connection.return_value.__exit__.return_value = False

    loader = PostgresLoader(connector=mock_db)
    run_id = loader.start_pipeline_run(pipeline_name="datapulse_daily_etl", execution_id="exec-7")
    assert run_id == 7
    _, _, issues, _ = DataQualityEngine(processed_dir=tmp_path).validate_sales(
        pd.DataFrame([_make_sales_row()]), save_quarantine=False
    )
    assert loader.log_quality_issues(run_id, issues) == len(issues)
