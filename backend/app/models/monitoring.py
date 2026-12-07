"""SQLAlchemy ORM models for ops monitoring and data quality tables."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = {"schema": "ops"}

    run_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    pipeline_name: Mapped[str] = mapped_column(String(150), nullable=False)
    dag_id: Mapped[str | None] = mapped_column(String(150))
    task_id: Mapped[str | None] = mapped_column(String(150))
    execution_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(50), nullable=False, default="scheduled")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_seconds: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    records_extracted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_transformed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_loaded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DataQualityLog(Base):
    __tablename__ = "data_quality_logs"
    __table_args__ = {"schema": "ops"}

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("ops.pipeline_runs.run_id", ondelete="SET NULL")
    )
    schema_name: Mapped[str] = mapped_column(String(64), nullable=False, default="staging")
    table_name: Mapped[str] = mapped_column(String(150), nullable=False)
    rule_name: Mapped[str] = mapped_column(String(150), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="error")
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    records_checked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failure_rate: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False, default=0)
    sample_failures: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    details: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
