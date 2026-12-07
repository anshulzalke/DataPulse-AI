"""FastAPI application entrypoint for DataPulse AI."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import api_router
from backend.app.core.config import get_settings
from backend.app.core.database import check_database_health

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="DataPulse AI Data Engineering, NL2SQL Analytics, and RAG Knowledge Base API",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["Root"])
def read_root() -> dict[str, str]:
    """Service metadata endpoint."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "api_prefix": settings.api_v1_prefix,
    }


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Container healthcheck endpoint used by Docker Compose."""
    db_ok = check_database_health()
    return {
        "status": "ok",
        "database": "connected" if db_ok else "disconnected",
    }
