"""Executive Analytics REST endpoints backed by the dw Star Schema views."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_readonly_db
from backend.app.schemas.analytics import (
    AnalyticsOverviewResponse,
    CategoryPerformanceItem,
    KPISummary,
    MonthlySalesItem,
    RegionalSalesItem,
)
from backend.app.services.monitoring_service import MonitoringService

router = APIRouter(prefix="/analytics", tags=["Analytics"])
monitoring_service = MonitoringService()


@router.get("/kpis", response_model=KPISummary)
def get_kpis(db: Session = Depends(get_readonly_db)) -> dict:
    """Return headline executive KPI metrics."""
    return monitoring_service.get_kpis(db)


@router.get("/monthly-sales", response_model=list[MonthlySalesItem])
def get_monthly_sales(
    year: int | None = Query(default=None, ge=2000, le=2100),
    limit: int = Query(default=36, ge=1, le=240),
    db: Session = Depends(get_readonly_db),
) -> list[dict]:
    """Return monthly sales revenue, profit, and MoM growth metrics."""
    return monitoring_service.get_monthly_sales(db, year=year, limit=limit)


@router.get("/category-performance", response_model=list[CategoryPerformanceItem])
def get_category_performance(db: Session = Depends(get_readonly_db)) -> list[dict]:
    """Return product category revenue, margin, and market-share breakdown."""
    return monitoring_service.get_category_performance(db)


@router.get("/regional-sales", response_model=list[RegionalSalesItem])
def get_regional_sales(db: Session = Depends(get_readonly_db)) -> list[dict]:
    """Return regional sales performance metrics."""
    return monitoring_service.get_regional_sales(db)


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(db: Session = Depends(get_readonly_db)) -> dict:
    """Return combined KPIs, monthly trends, category, and regional analytics."""
    return monitoring_service.get_analytics_overview(db)
