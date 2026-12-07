"""Pydantic schemas for Pipeline Monitoring endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PipelineRunItem(BaseModel):
    run_id: int
    pipeline_name: str
    dag_id: str | None = None
    task_id: str | None = None
    execution_id: str | None = None
    status: str
    trigger_type: str
    started_at: str | None = None
    completed_at: str | None = None
    duration_seconds: float | None = None
    records_extracted: int = 0
    records_transformed: int = 0
    records_loaded: int = 0
    records_rejected: int = 0
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class PipelineMonitoringSummary(BaseModel):
    total_runs: int = 0
    successful_runs: int = 0
    failed_runs: int = 0
    partial_success_runs: int = 0
    success_rate_pct: float = 0.0
    avg_duration_seconds: float = 0.0
    total_records_loaded: int = 0
    total_records_rejected: int = 0
    latest_status: str | None = None


class PipelineRunsResponse(BaseModel):
    summary: PipelineMonitoringSummary
    runs: list[PipelineRunItem] = Field(default_factory=list)
