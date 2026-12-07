"""Data quality rule definitions for missing values, duplicates, types, and business rules."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import pandas as pd

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class QualityIssue:
    """Structured summary of a single data quality rule evaluation."""

    rule_name: str
    rule_type: str
    severity: str
    schema_name: str
    table_name: str
    records_checked: int
    records_failed: int
    failure_rate: float
    status: str
    details: str
    sample_failures: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize issue to a plain dictionary."""
        return asdict(self)


@dataclass
class RuleEvaluation:
    """Result of applying one validation rule against a DataFrame."""

    issue: QualityIssue
    failed_mask: pd.Series


@dataclass
class ValidationRule:
    """Declarative validation rule pairing metadata with a row-level evaluator."""

    rule_name: str
    rule_type: str
    severity: str
    schema_name: str
    table_name: str
    description: str
    evaluator: Callable[[pd.DataFrame], pd.Series]

    def evaluate(self, df: pd.DataFrame, max_samples: int = 5) -> RuleEvaluation:
        """Evaluate the rule across df and return both QualityIssue and boolean failure mask."""
        total = len(df)
        if total == 0:
            empty_mask = pd.Series(dtype=bool, index=df.index)
            issue = QualityIssue(
                rule_name=self.rule_name,
                rule_type=self.rule_type,
                severity=self.severity,
                schema_name=self.schema_name,
                table_name=self.table_name,
                records_checked=0,
                records_failed=0,
                failure_rate=0.0,
                status="passed",
                details=f"{self.description} (0 records checked)",
                sample_failures=[],
            )
            return RuleEvaluation(issue=issue, failed_mask=empty_mask)

        failed_mask = self.evaluator(df).fillna(False).astype(bool)
        failed_count = int(failed_mask.sum())
        failure_rate = round(failed_count / total, 4)

        if failed_count == 0:
            status = "passed"
        elif self.severity in ("warning", "info"):
            status = "warned"
        else:
            status = "failed"

        samples: list[dict[str, Any]] = []
        if failed_count > 0:
            raw_samples = df.loc[failed_mask].head(max_samples).to_dict(orient="records")
            for row in raw_samples:
                cleaned = {
                    k: (None if pd.isna(v) else v)
                    for k, v in row.items()
                }
                samples.append(cleaned)

        details = (
            f"{self.description}: {failed_count}/{total} records failed "
            f"({failure_rate * 100:.2f}%)"
            if failed_count > 0
            else f"{self.description}: all {total} records passed"
        )

        issue = QualityIssue(
            rule_name=self.rule_name,
            rule_type=self.rule_type,
            severity=self.severity,
            schema_name=self.schema_name,
            table_name=self.table_name,
            records_checked=total,
            records_failed=failed_count,
            failure_rate=failure_rate,
            status=status,
            details=details,
            sample_failures=samples,
        )
        return RuleEvaluation(issue=issue, failed_mask=failed_mask)


def _is_missing_series(series: pd.Series) -> pd.Series:
    is_na = series.isna()
    is_blank = series.astype(str).str.strip().isin(["", "nan", "None", "NULL", "null"])
    return is_na | is_blank


def not_null_rule(
    column: str,
    *,
    schema_name: str = "staging",
    table_name: str = "stg_sales",
    rule_name: str | None = None,
    severity: str = "error",
) -> ValidationRule:
    """Flag rows where a required column is missing, null, or blank."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        if column not in df.columns:
            return pd.Series(True, index=df.index)
        return _is_missing_series(df[column])

    return ValidationRule(
        rule_name=rule_name or f"{column}_not_null",
        rule_type="not_null",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Column '{column}' must not be null or empty",
        evaluator=_eval,
    )


def unique_rule(
    subset: list[str],
    *,
    schema_name: str = "staging",
    table_name: str = "stg_sales",
    rule_name: str | None = None,
    keep: str | bool = "first",
    severity: str = "error",
) -> ValidationRule:
    """Flag duplicate key combinations (ignoring rows where any key part is null)."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        if not all(col in df.columns for col in subset):
            return pd.Series(False, index=df.index)
        has_null = pd.Series(False, index=df.index)
        for col in subset:
            has_null = has_null | _is_missing_series(df[col])
        normalized = df[subset].apply(lambda s: s.astype(str).str.strip())
        dups = normalized.duplicated(keep=keep)
        return dups & (~has_null)

    key_label = "_".join(subset)
    return ValidationRule(
        rule_name=rule_name or f"unique_{key_label}",
        rule_type="unique",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Key ({', '.join(subset)}) must be unique",
        evaluator=_eval,
    )


def numeric_type_rule(
    column: str,
    *,
    schema_name: str = "staging",
    table_name: str = "stg_sales",
    allow_null: bool = True,
    rule_name: str | None = None,
    severity: str = "error",
) -> ValidationRule:
    """Flag rows where a non-null column value cannot be parsed as a number."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        if column not in df.columns:
            return pd.Series(not allow_null, index=df.index)
        missing = _is_missing_series(df[column])
        parsed = pd.to_numeric(df[column], errors="coerce")
        invalid_parse = (~missing) & parsed.isna()
        return invalid_parse if allow_null else (missing | invalid_parse)

    return ValidationRule(
        rule_name=rule_name or f"{column}_valid_numeric",
        rule_type="invalid_type",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Column '{column}' must be a valid numeric value",
        evaluator=_eval,
    )


def date_format_rule(
    column: str,
    *,
    schema_name: str = "staging",
    table_name: str = "stg_sales",
    allow_null: bool = False,
    rule_name: str | None = None,
    severity: str = "error",
) -> ValidationRule:
    """Flag rows where a date column is missing (when required) or malformed."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        if column not in df.columns:
            return pd.Series(not allow_null, index=df.index)
        missing = _is_missing_series(df[column])
        parsed = pd.to_datetime(df[column], errors="coerce")
        invalid_date = (~missing) & parsed.isna()
        return invalid_date if allow_null else (missing | invalid_date)

    return ValidationRule(
        rule_name=rule_name or f"{column}_valid_date",
        rule_type="invalid_type",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Column '{column}' must be a valid calendar date",
        evaluator=_eval,
    )


def email_format_rule(
    column: str = "email",
    *,
    schema_name: str = "staging",
    table_name: str = "stg_customers",
    allow_null: bool = False,
    rule_name: str | None = None,
    severity: str = "error",
) -> ValidationRule:
    """Flag rows with missing or syntactically invalid email addresses."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        if column not in df.columns:
            return pd.Series(not allow_null, index=df.index)
        missing = _is_missing_series(df[column])
        valid_match = df[column].astype(str).str.strip().str.match(EMAIL_REGEX, na=False)
        invalid_fmt = (~missing) & (~valid_match)
        return invalid_fmt if allow_null else (missing | invalid_fmt)

    return ValidationRule(
        rule_name=rule_name or f"{column}_valid_format",
        rule_type="invalid_type",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Column '{column}' must be a valid email address",
        evaluator=_eval,
    )


def positive_number_rule(
    column: str,
    *,
    strictly_positive: bool = True,
    schema_name: str = "staging",
    table_name: str = "stg_sales",
    rule_name: str | None = None,
    severity: str = "error",
) -> ValidationRule:
    """Flag numeric rows violating > 0 (or >= 0) business constraints."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        if column not in df.columns:
            return pd.Series(False, index=df.index)
        parsed = pd.to_numeric(df[column], errors="coerce")
        valid_num = parsed.notna()
        if strictly_positive:
            return valid_num & (parsed <= 0)
        return valid_num & (parsed < 0)

    op = "> 0" if strictly_positive else ">= 0"
    return ValidationRule(
        rule_name=rule_name or f"{column}_positive",
        rule_type="business_rule",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Column '{column}' must satisfy {op}",
        evaluator=_eval,
    )


def max_discount_rule(
    *,
    max_discount_ratio: float = 0.50,
    discount_pct_col: str = "discount_pct",
    discount_amt_col: str = "discount_amount",
    quantity_col: str = "quantity",
    unit_price_col: str = "unit_price",
    schema_name: str = "staging",
    table_name: str = "stg_sales",
    rule_name: str = "discount_within_threshold",
    severity: str = "error",
) -> ValidationRule:
    """Flag sales lines whose discount exceeds the allowed ratio (default 50%)."""

    def _eval(df: pd.DataFrame) -> pd.Series:
        failed = pd.Series(False, index=df.index)
        if discount_pct_col in df.columns:
            pct = pd.to_numeric(df[discount_pct_col], errors="coerce")
            failed = failed | (pct.notna() & (pct > max_discount_ratio * 100.0))

        if all(c in df.columns for c in (discount_amt_col, quantity_col, unit_price_col)):
            qty = pd.to_numeric(df[quantity_col], errors="coerce")
            price = pd.to_numeric(df[unit_price_col], errors="coerce")
            disc_amt = pd.to_numeric(df[discount_amt_col], errors="coerce")
            gross = qty * price
            valid = qty.notna() & price.notna() & disc_amt.notna() & (gross > 0)
            failed = failed | (valid & (disc_amt > gross * max_discount_ratio))
        return failed

    return ValidationRule(
        rule_name=rule_name,
        rule_type="business_rule",
        severity=severity,
        schema_name=schema_name,
        table_name=table_name,
        description=f"Discount must not exceed {max_discount_ratio * 100:.0f}% of gross amount",
        evaluator=_eval,
    )


def build_sales_rules(max_discount_ratio: float = 0.50) -> list[ValidationRule]:
    """Return the standard validation rule suite for sales transactions."""
    return [
        not_null_rule("order_id", table_name="stg_sales"),
        not_null_rule("customer_id", table_name="stg_sales"),
        not_null_rule("product_id", table_name="stg_sales"),
        not_null_rule("unit_price", table_name="stg_sales"),
        not_null_rule("quantity", table_name="stg_sales"),
        unique_rule(["order_id", "order_line_id"], table_name="stg_sales", rule_name="unique_order_id_line"),
        numeric_type_rule("quantity", table_name="stg_sales", allow_null=False),
        numeric_type_rule("unit_price", table_name="stg_sales", allow_null=False),
        numeric_type_rule("discount_amount", table_name="stg_sales", allow_null=True),
        date_format_rule("order_date", table_name="stg_sales", allow_null=False),
        positive_number_rule("quantity", strictly_positive=True, table_name="stg_sales"),
        positive_number_rule("unit_price", strictly_positive=True, table_name="stg_sales"),
        max_discount_rule(max_discount_ratio=max_discount_ratio, table_name="stg_sales"),
    ]


def build_customer_rules() -> list[ValidationRule]:
    """Return the standard validation rule suite for customer records."""
    return [
        not_null_rule("customer_id", table_name="stg_customers"),
        not_null_rule("full_name", table_name="stg_customers"),
        unique_rule(["customer_id"], table_name="stg_customers", rule_name="unique_customer_id"),
        email_format_rule("email", table_name="stg_customers", allow_null=False),
        date_format_rule("signup_date", table_name="stg_customers", allow_null=True),
    ]


def build_product_rules() -> list[ValidationRule]:
    """Return the standard validation rule suite for product catalog records."""
    return [
        not_null_rule("product_id", table_name="stg_products"),
        not_null_rule("product_name", table_name="stg_products"),
        not_null_rule("category", table_name="stg_products"),
        unique_rule(["product_id"], table_name="stg_products", rule_name="unique_product_id"),
        numeric_type_rule("unit_price", table_name="stg_products", allow_null=False),
        numeric_type_rule("unit_cost", table_name="stg_products", allow_null=False),
        positive_number_rule("unit_price", strictly_positive=True, table_name="stg_products"),
        positive_number_rule("unit_cost", strictly_positive=False, table_name="stg_products"),
    ]
