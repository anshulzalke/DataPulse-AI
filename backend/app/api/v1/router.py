"""API v1 router aggregating analytics, NL2SQL, RAG, and monitoring endpoints."""

from fastapi import APIRouter

from backend.app.api.v1.endpoints_analytics import router as analytics_router
from backend.app.api.v1.endpoints_monitoring import router as monitoring_router
from backend.app.api.v1.endpoints_nl2sql import router as nl2sql_router
from backend.app.api.v1.endpoints_rag import router as rag_router

api_router = APIRouter()
api_router.include_router(analytics_router)
api_router.include_router(nl2sql_router)
api_router.include_router(rag_router)
api_router.include_router(monitoring_router)
