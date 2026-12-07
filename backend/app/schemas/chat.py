"""Pydantic schemas for NL2SQL and RAG Knowledge Base endpoints."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class NL2SQLRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)


class ChartSeriesItem(BaseModel):
    key: str
    label: str


class ChartConfig(BaseModel):
    chart_type: str = Field(default="table")
    title: str = Field(default="Query Results")
    x_key: str | None = None
    y_keys: list[str] = Field(default_factory=list)
    series: list[ChartSeriesItem] = Field(default_factory=list)
    data: list[dict[str, Any]] = Field(default_factory=list)


class NL2SQLResponse(BaseModel):
    sql_query: str
    rows: list[dict[str, Any]] = Field(default_factory=list)
    chart_config: ChartConfig
    summary: str


class RAGIngestResponse(BaseModel):
    document_id: str
    filename: str
    document_type: str
    chunks_stored: int
    pages_processed: int
    status: str = "ingested"


class RAGQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1500)
    top_k: int = Field(default=4, ge=1, le=20)


class RAGSourceCitation(BaseModel):
    filename: str
    page_number: int
    chunk_index: int
    similarity: float
    excerpt: str


class RAGQueryResponse(BaseModel):
    answer: str
    citations: list[RAGSourceCitation] = Field(default_factory=list)
    chunks_retrieved: int = 0


class DocumentSummary(BaseModel):
    document_id: str
    document_name: str
    document_type: str
    chunk_count: int
    created_at: str | None = None
