"""Pydantic schemas for Data Quality Monitoring endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DataQualityLogItem(BaseModel):
    log_id: int
    run_id: int | None = None
    schema_name: str
    table_name: str
    rule_name: str
    rule_type: str
    severity: str
    status: str
    records_checked: int = 0
    records_failed: int = 0
    failure_rate: float = 0.0
    sample_failures: list[dict[str, Any]] = Field(default_factory=list)
    details: str | None = None
    checked_at: str | None = None


class DataQualitySummary(BaseModel):
    total_checks: int = 0
    passed_checks: int = 0
    warned_checks: int = 0
    failed_checks: int = 0
    pass_rate_pct: float = 0.0
    total_records_checked: int = 0
    total_records_failed: int = 0


class DataQualityResponse(BaseModel):
    summary: DataQualitySummary
    logs: list[DataQualityLogItem] = Field(default_factory=list)
