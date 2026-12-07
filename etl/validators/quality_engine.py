"""Data Quality Engine: executes rules, computes quality score, and quarantines bad rows."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple, Sequence

import pandas as pd

from etl.config import get_config
from etl.utils.logger import get_logger
from etl.validators.rules import (
    QualityIssue,
    ValidationRule,
    build_customer_rules,
    build_product_rules,
    build_sales_rules,
)

logger = get_logger(__name__)


class QualityValidationResult(NamedTuple):
    """Unpackable 4-tuple returned by DataQualityEngine.validate."""

    clean_df: pd.DataFrame
    quarantined_df: pd.DataFrame
    issues: list[QualityIssue]
    quality_score_pct: float


class DataQualityEngine:
    """Runs declarative validation rules and isolates anomalous records."""

    def __init__(
        self,
        processed_dir: str | Path | None = None,
        max_discount_pct: float | None = None,
    ) -> None:
        cfg = get_config()
        self.processed_dir = Path(processed_dir or cfg.processed_data_dir)
        self.max_discount_pct = (
            max_discount_pct if max_discount_pct is not None else cfg.max_discount_pct
        )

    def _get_default_rules(self, dataset: str) -> list[ValidationRule]:
        normalized = dataset.strip().lower()
        if normalized == "sales":
            return build_sales_rules(max_discount_ratio=self.max_discount_pct)
        if normalized == "customers":
            return build_customer_rules()
        if normalized == "products":
            return build_product_rules()
        raise ValueError(f"Unsupported dataset '{dataset}' and no custom rules provided")

    def validate(
        self,
        df: pd.DataFrame,
        dataset: str = "sales",
        rules: Sequence[ValidationRule] | None = None,
        save_quarantine: bool = True,
        batch_id: str | None = None,
    ) -> QualityValidationResult:
        """Validate df and return (clean_df, quarantined_df, issues, quality_score_pct)."""
        active_rules = list(rules) if rules is not None else self._get_default_rules(dataset)
        issues: list[QualityIssue] = []

        if df.empty:
            for rule in active_rules:
                issues.append(rule.evaluate(df).issue)
            empty_quarantine = df.copy()
            empty_quarantine["quarantine_reasons"] = pd.Series(dtype=str)
            return QualityValidationResult(df.copy(), empty_quarantine, issues, 100.0)

        row_reasons: dict[int | str, list[str]] = {idx: [] for idx in df.index}
        quarantine_mask = pd.Series(False, index=df.index)

        for rule in active_rules:
            evaluation = rule.evaluate(df)
            issues.append(evaluation.issue)

            if rule.severity in ("error", "critical") and evaluation.failed_mask.any():
                quarantine_mask = quarantine_mask | evaluation.failed_mask
                for idx in df.index[evaluation.failed_mask]:
                    row_reasons[idx].append(rule.rule_name)

        clean_df = df.loc[~quarantine_mask].copy().reset_index(drop=True)
        quarantined_df = df.loc[quarantine_mask].copy()

        if not quarantined_df.empty:
            quarantined_df["quarantine_reasons"] = [
                "; ".join(row_reasons[idx]) for idx in quarantined_df.index
            ]
            quarantined_df["quarantined_at"] = datetime.now(timezone.utc).isoformat()
            quarantined_df = quarantined_df.reset_index(drop=True)

            if save_quarantine:
                self._persist_quarantine(quarantined_df, dataset=dataset, batch_id=batch_id)
        else:
            quarantined_df["quarantine_reasons"] = pd.Series(dtype=str)
            quarantined_df["quarantined_at"] = pd.Series(dtype=str)

        quality_score_pct = round((len(clean_df) / len(df)) * 100.0, 2)
        logger.info(
            "Quality check [%s]: total=%d clean=%d quarantined=%d score=%.2f%%",
            dataset,
            len(df),
            len(clean_df),
            len(quarantined_df),
            quality_score_pct,
        )

        return QualityValidationResult(
            clean_df=clean_df,
            quarantined_df=quarantined_df,
            issues=issues,
            quality_score_pct=quality_score_pct,
        )

    def _persist_quarantine(
        self,
        quarantined_df: pd.DataFrame,
        dataset: str,
        batch_id: str | None = None,
    ) -> Path:
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        suffix = batch_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_path = self.processed_dir / f"quarantined_{dataset}_{suffix}.csv"
        quarantined_df.to_csv(out_path, index=False)
        logger.warning(
            "Saved %d quarantined %s rows to %s",
            len(quarantined_df),
            dataset,
            out_path,
        )
        return out_path

    def validate_sales(
        self, df: pd.DataFrame, save_quarantine: bool = True, batch_id: str | None = None
    ) -> QualityValidationResult:
        """Convenience wrapper for validating sales records."""
        return self.validate(df, dataset="sales", save_quarantine=save_quarantine, batch_id=batch_id)

    def validate_customers(
        self, df: pd.DataFrame, save_quarantine: bool = True, batch_id: str | None = None
    ) -> QualityValidationResult:
        """Convenience wrapper for validating customer records."""
        return self.validate(
            df, dataset="customers", save_quarantine=save_quarantine, batch_id=batch_id
        )

    def validate_products(
        self, df: pd.DataFrame, save_quarantine: bool = True, batch_id: str | None = None
    ) -> QualityValidationResult:
        """Convenience wrapper for validating product records."""
        return self.validate(
            df, dataset="products", save_quarantine=save_quarantine, batch_id=batch_id
        )
