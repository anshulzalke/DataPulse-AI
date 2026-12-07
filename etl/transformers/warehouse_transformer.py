"""Warehouse Star Schema transformer mapping cleaned data to dw dimensions and facts."""

from __future__ import annotations

from datetime import date

import pandas as pd

from etl.utils.logger import get_logger

logger = get_logger(__name__)


class WarehouseTransformer:
    """Transforms cleaned staging DataFrames into Star Schema dimension and fact tables."""

    DIM_CUSTOMER_COLS = [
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

    DIM_PRODUCT_COLS = [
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

    FACT_SALES_COLS = [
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

    def prepare_dim_customers(self, customers_df: pd.DataFrame) -> pd.DataFrame:
        """Project cleaned customer data to dw.dim_customers columns."""
        if customers_df.empty:
            return pd.DataFrame(columns=self.DIM_CUSTOMER_COLS)
        out = customers_df.copy()
        for col in self.DIM_CUSTOMER_COLS:
            if col not in out.columns:
                out[col] = None
        return out[self.DIM_CUSTOMER_COLS].drop_duplicates(subset=["customer_id"]).reset_index(drop=True)

    def prepare_dim_products(self, products_df: pd.DataFrame) -> pd.DataFrame:
        """Project cleaned product data to dw.dim_products columns."""
        if products_df.empty:
            return pd.DataFrame(columns=self.DIM_PRODUCT_COLS)
        out = products_df.copy()
        for col in self.DIM_PRODUCT_COLS:
            if col not in out.columns:
                out[col] = None
        return out[self.DIM_PRODUCT_COLS].drop_duplicates(subset=["product_id"]).reset_index(drop=True)

    def prepare_dim_date(self, sales_df: pd.DataFrame) -> pd.DataFrame:
        """Generate dw.dim_date records for all distinct order_date values in sales_df."""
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
        if sales_df.empty or "order_date" not in sales_df.columns:
            return pd.DataFrame(columns=cols)

        unique_dates = sorted(
            {
                d if isinstance(d, date) else pd.to_datetime(d).date()
                for d in sales_df["order_date"].dropna().tolist()
            }
        )
        rows = []
        for dt in unique_dates:
            ts = pd.Timestamp(dt)
            dow_pg = (dt.weekday() + 1) % 7  # Match PostgreSQL EXTRACT(DOW): 0=Sunday .. 6=Saturday
            rows.append(
                {
                    "date_key": int(dt.strftime("%Y%m%d")),
                    "full_date": dt,
                    "year": dt.year,
                    "quarter": int(ts.quarter),
                    "month": dt.month,
                    "month_name": ts.strftime("%B"),
                    "month_short": ts.strftime("%b"),
                    "year_month": dt.strftime("%Y-%m"),
                    "week_of_year": int(dt.isocalendar().week),
                    "day_of_month": dt.day,
                    "day_of_week": dow_pg,
                    "day_name": ts.strftime("%A"),
                    "is_weekend": dow_pg in (0, 6),
                    "is_holiday": False,
                    "fiscal_year": dt.year,
                    "fiscal_quarter": int(ts.quarter),
                }
            )
        return pd.DataFrame(rows, columns=cols)

    def prepare_fact_sales(
        self,
        sales_df: pd.DataFrame,
        customer_key_map: dict[str, int],
        product_key_map: dict[str, int],
        product_cost_map: dict[str, float] | None = None,
        batch_id: str | None = None,
    ) -> pd.DataFrame:
        """Resolve dimension surrogate keys and compute financial measures for dw.fact_sales."""
        if sales_df.empty:
            return pd.DataFrame(columns=self.FACT_SALES_COLS)

        df = sales_df.copy()
        df["date_key"] = df["order_date"].apply(
            lambda d: int(d.strftime("%Y%m%d")) if isinstance(d, date) else int(pd.Timestamp(d).strftime("%Y%m%d"))
        )
        df["customer_key"] = df["customer_id"].map(customer_key_map)
        df["product_key"] = df["product_id"].map(product_key_map)

        unmatched = df["customer_key"].isna() | df["product_key"].isna()
        if unmatched.any():
            logger.warning(
                "Dropping %d sales rows with unmatched customer_id or product_id foreign keys",
                int(unmatched.sum()),
            )
            df = df.loc[~unmatched].copy()

        if df.empty:
            return pd.DataFrame(columns=self.FACT_SALES_COLS)

        df["customer_key"] = df["customer_key"].astype(int)
        df["product_key"] = df["product_key"].astype(int)

        cost_lookup = product_cost_map or {}
        df["unit_cost"] = df["product_id"].map(lambda pid: round(float(cost_lookup.get(pid, 0.0)), 2))
        df["gross_amount"] = (df["quantity"] * df["unit_price"]).round(2)
        df["net_amount"] = (df["gross_amount"] - df["discount_amount"]).round(2)
        df["cost_amount"] = (df["quantity"] * df["unit_cost"]).round(2)
        df["profit_amount"] = (df["net_amount"] - df["cost_amount"]).round(2)

        if batch_id is not None:
            df["batch_id"] = batch_id
        elif "batch_id" not in df.columns:
            df["batch_id"] = None

        for col in self.FACT_SALES_COLS:
            if col not in df.columns:
                df[col] = None

        return df[self.FACT_SALES_COLS].reset_index(drop=True)
