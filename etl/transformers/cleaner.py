"""Data cleaning and normalization transformers for staging and warehouse layers."""

from __future__ import annotations

import pandas as pd

from etl.utils.logger import get_logger

logger = get_logger(__name__)


def _strip_string_columns(df: pd.DataFrame) -> pd.DataFrame:
    cleaned = df.copy()
    for col in cleaned.select_dtypes(include=["object", "string"]).columns:
        cleaned[col] = cleaned[col].apply(
            lambda v: v.strip() if isinstance(v, str) else v
        )
    return cleaned


def _to_bool(series: pd.Series, default: bool = True) -> pd.Series:
    def _parse(val: object) -> bool:
        if pd.isna(val):
            return default
        if isinstance(val, bool):
            return val
        text = str(val).strip().lower()
        if text in ("true", "1", "yes", "y", "t"):
            return True
        if text in ("false", "0", "no", "n", "f"):
            return False
        return default

    return series.apply(_parse).astype(bool)


class DataCleaner:
    """Standardizes validated sales, customer, and product DataFrames."""

    def clean_sales(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize types, text casing, defaults, and derived totals on valid sales rows."""
        if df.empty:
            return df.copy()

        cleaned = _strip_string_columns(df)

        if "order_line_id" not in cleaned.columns:
            cleaned["order_line_id"] = "LINE-1"
        else:
            cleaned["order_line_id"] = cleaned["order_line_id"].fillna("LINE-1")

        cleaned["order_date"] = pd.to_datetime(cleaned["order_date"], errors="coerce").dt.date
        cleaned["quantity"] = pd.to_numeric(cleaned["quantity"], errors="coerce").astype(int)
        cleaned["unit_price"] = pd.to_numeric(cleaned["unit_price"], errors="coerce").round(2)

        for col in ("discount_amount", "tax_amount"):
            if col in cleaned.columns:
                cleaned[col] = (
                    pd.to_numeric(cleaned[col], errors="coerce").fillna(0.0).round(2)
                )
            else:
                cleaned[col] = 0.0

        gross = (cleaned["quantity"] * cleaned["unit_price"]).round(2)
        if "total_amount" in cleaned.columns:
            parsed_total = pd.to_numeric(cleaned["total_amount"], errors="coerce").round(2)
            cleaned["total_amount"] = parsed_total.fillna(
                (gross - cleaned["discount_amount"] + cleaned["tax_amount"]).round(2)
            )
        else:
            cleaned["total_amount"] = (
                gross - cleaned["discount_amount"] + cleaned["tax_amount"]
            ).round(2)

        defaults = {
            "currency": "USD",
            "order_status": "completed",
            "channel": "Online",
            "payment_method": "Credit Card",
            "region": "Unknown",
            "country": "Unknown",
        }
        for col, default_val in defaults.items():
            if col not in cleaned.columns:
                cleaned[col] = default_val
            else:
                cleaned[col] = cleaned[col].replace("", pd.NA).fillna(default_val)

        cleaned["currency"] = cleaned["currency"].astype(str).str.upper()
        cleaned["order_status"] = cleaned["order_status"].astype(str).str.lower()

        logger.info("Cleaned %d sales rows", len(cleaned))
        return cleaned.reset_index(drop=True)

    def clean_customers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize customer names, emails, signup dates, and boolean flags."""
        if df.empty:
            return df.copy()

        cleaned = _strip_string_columns(df)

        if "first_name" not in cleaned.columns:
            cleaned["first_name"] = None
        if "last_name" not in cleaned.columns:
            cleaned["last_name"] = None

        missing_full = cleaned["full_name"].isna() | (cleaned["full_name"].astype(str) == "")
        if missing_full.any():
            combined = (
                cleaned.loc[missing_full, "first_name"].fillna("")
                + " "
                + cleaned.loc[missing_full, "last_name"].fillna("")
            ).str.strip()
            cleaned.loc[missing_full, "full_name"] = combined

        cleaned["email"] = cleaned["email"].astype(str).str.strip().str.lower()

        if "signup_date" in cleaned.columns:
            parsed_dates = pd.to_datetime(cleaned["signup_date"], errors="coerce").dt.date
            cleaned["signup_date"] = parsed_dates.where(parsed_dates.notna(), None)
        else:
            cleaned["signup_date"] = None

        if "is_active" in cleaned.columns:
            cleaned["is_active"] = _to_bool(cleaned["is_active"], default=True)
        else:
            cleaned["is_active"] = True

        for col, default_val in (("segment", "Consumer"), ("region", "Unknown"), ("country", "Unknown")):
            if col not in cleaned.columns:
                cleaned[col] = default_val
            else:
                cleaned[col] = cleaned[col].replace("", pd.NA).fillna(default_val)

        logger.info("Cleaned %d customer rows", len(cleaned))
        return cleaned.reset_index(drop=True)

    def clean_products(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize product attributes, pricing fields, and active flags."""
        if df.empty:
            return df.copy()

        cleaned = _strip_string_columns(df)
        cleaned["unit_cost"] = pd.to_numeric(cleaned["unit_cost"], errors="coerce").fillna(0.0).round(2)
        cleaned["unit_price"] = pd.to_numeric(cleaned["unit_price"], errors="coerce").fillna(0.0).round(2)

        if "currency" not in cleaned.columns:
            cleaned["currency"] = "USD"
        else:
            cleaned["currency"] = cleaned["currency"].fillna("USD").astype(str).str.upper()

        if "is_active" in cleaned.columns:
            cleaned["is_active"] = _to_bool(cleaned["is_active"], default=True)
        else:
            cleaned["is_active"] = True

        logger.info("Cleaned %d product rows", len(cleaned))
        return cleaned.reset_index(drop=True)
