"""Pydantic schemas for Executive Analytics endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class KPISummary(BaseModel):
    total_revenue: float = 0.0
    gross_revenue: float = 0.0
    total_profit: float = 0.0
    profit_margin_pct: float = 0.0
    total_orders: int = 0
    total_units_sold: int = 0
    avg_order_value: float = 0.0
    total_customers: int = 0
    active_products: int = 0


class MonthlySalesItem(BaseModel):
    year: int
    month: int
    month_name: str
    month_short: str
    year_month: str
    total_orders: int
    total_line_items: int
    unique_customers: int
    total_quantity: int
    gross_revenue: float
    total_discounts: float
    total_tax: float
    net_revenue: float
    total_cost: float
    total_profit: float
    profit_margin_pct: float | None = None
    avg_order_value: float | None = None
    mom_growth_pct: float | None = None


class CategoryPerformanceItem(BaseModel):
    category: str
    product_count: int
    brand_count: int
    total_orders: int
    total_quantity: int
    gross_revenue: float
    total_discounts: float
    net_revenue: float
    total_cost: float
    total_profit: float
    profit_margin_pct: float | None = None
    avg_unit_price: float | None = None
    revenue_share_pct: float | None = None
    revenue_rank: int


class RegionalSalesItem(BaseModel):
    region: str
    country_count: int
    unique_customers: int
    total_orders: int
    total_quantity: int
    gross_revenue: float
    total_discounts: float
    net_revenue: float
    total_cost: float
    total_profit: float
    profit_margin_pct: float | None = None
    avg_order_value: float | None = None
    revenue_share_pct: float | None = None
    revenue_rank: int


class AnalyticsOverviewResponse(BaseModel):
    kpis: KPISummary
    monthly_sales: list[MonthlySalesItem] = Field(default_factory=list)
    category_performance: list[CategoryPerformanceItem] = Field(default_factory=list)
    regional_sales: list[RegionalSalesItem] = Field(default_factory=list)
