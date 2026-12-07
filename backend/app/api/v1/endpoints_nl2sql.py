"""Natural-Language to Read-Only SQL (NL2SQL) REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_readonly_db
from backend.app.core.security import ALLOWED_DW_RELATIONS, SQLSecurityError
from backend.app.schemas.chat import NL2SQLRequest, NL2SQLResponse
from backend.app.services.nl2sql_service import NL2SQLService

router = APIRouter(prefix="/nl2sql", tags=["NL2SQL"])
nl2sql_service = NL2SQLService()


@router.post("/query", response_model=NL2SQLResponse)
def query_warehouse_nl2sql(
    payload: NL2SQLRequest,
    db: Session = Depends(get_readonly_db),
) -> dict:
    """Convert a natural-language business question into validated read-only SQL and chart config."""
    try:
        return nl2sql_service.ask(db, payload.question)
    except SQLSecurityError as sec_exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"SQL security guard blocked query: {sec_exc}",
        ) from sec_exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute NL2SQL query: {exc}",
        ) from exc


@router.get("/schema")
def get_allowed_schema() -> dict:
    """Return permitted dw.* relations and sample business questions."""
    return {
        "allowed_relations": sorted(ALLOWED_DW_RELATIONS),
        "sample_questions": [
            "Show monthly net revenue and MoM growth trend",
            "Which product categories have the highest profit margin?",
            "Break down regional sales revenue and average order value",
            "What are the top 10 best selling products by net revenue?",
            "Compare revenue across customer segments",
        ],
    }
