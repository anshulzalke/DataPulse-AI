"""Pipeline telemetry and Data Quality Monitoring REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.database import check_database_health, get_db
from backend.app.schemas.monitoring import PipelineRunsResponse
from backend.app.schemas.quality import DataQualityResponse
from backend.app.services.monitoring_service import MonitoringService

router = APIRouter(prefix="/monitoring", tags=["Monitoring & Quality"])
monitoring_service = MonitoringService()


@router.get("/pipelines", response_model=PipelineRunsResponse)
def get_pipeline_runs(
    limit: int = Query(default=50, ge=1, le=500),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Return ETL pipeline run history and operational metrics."""
    return monitoring_service.get_pipeline_runs(db, limit=limit, status=status)


@router.get("/quality", response_model=DataQualityResponse)
def get_data_quality_logs(
    limit: int = Query(default=100, ge=1, le=500),
    status: str | None = Query(default=None),
    table_name: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Return data quality validation logs and summary pass rates."""
    return monitoring_service.get_data_quality_logs(
        db, limit=limit, status=status, table_name=table_name
    )


@router.get("/health")
def get_monitoring_health() -> dict[str, str]:
    """Check service and PostgreSQL connectivity status."""
    db_ok = check_database_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
    }
