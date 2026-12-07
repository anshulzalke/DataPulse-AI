"""Application configuration for the DataPulse AI FastAPI backend."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        """Typed backend settings loaded from environment variables and .env."""

        model_config = SettingsConfigDict(
            env_file=str(PROJECT_ROOT / ".env"),
            env_file_encoding="utf-8",
            extra="ignore",
        )

        app_name: str = Field(default="DataPulse AI API")
        app_version: str = Field(default="1.0.0")
        api_v1_prefix: str = Field(default="/api/v1")
        environment: str = Field(default="development", alias="ENVIRONMENT")
        log_level: str = Field(default="INFO", alias="LOG_LEVEL")

        # Database
        postgres_user: str = Field(default="datapulse", alias="POSTGRES_USER")
        postgres_password: str = Field(default="datapulse_password", alias="POSTGRES_PASSWORD")
        postgres_db: str = Field(default="datapulse", alias="POSTGRES_DB")
        postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
        postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
        database_url: str | None = Field(default=None, alias="DATABASE_URL")

        # LLM & Embeddings
        openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
        openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
        openai_embedding_model: str = Field(
            default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL"
        )

        # CORS & Storage
        cors_origins: str = Field(
            default="http://localhost:5173,http://localhost:3000", alias="CORS_ORIGINS"
        )
        docs_dir: Path = Field(default=PROJECT_ROOT / "data" / "docs")

        @property
        def sqlalchemy_url(self) -> str:
            if self.database_url:
                return self.database_url
            return (
                f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )

        @property
        def cors_origins_list(self) -> list[str]:
            return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

        @property
        def has_valid_openai_key(self) -> bool:
            key = (self.openai_api_key or "").strip()
            return bool(key) and not key.startswith("your_")

except ImportError:  # pragma: no cover
    from pydantic import BaseModel

    class Settings(BaseModel):  # type: ignore[no-redef]
        """Fallback settings when pydantic-settings is unavailable."""

        app_name: str = "DataPulse AI API"
        app_version: str = "1.0.0"
        api_v1_prefix: str = "/api/v1"
        environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
        log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

        postgres_user: str = Field(default_factory=lambda: os.getenv("POSTGRES_USER", "datapulse"))
        postgres_password: str = Field(
            default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "datapulse_password")
        )
        postgres_db: str = Field(default_factory=lambda: os.getenv("POSTGRES_DB", "datapulse"))
        postgres_host: str = Field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
        postgres_port: int = Field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", "5432")))
        database_url: str | None = Field(default_factory=lambda: os.getenv("DATABASE_URL"))

        openai_api_key: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
        openai_model: str = Field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
        openai_embedding_model: str = Field(
            default_factory=lambda: os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        )

        cors_origins: str = Field(
            default_factory=lambda: os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
        )
        docs_dir: Path = PROJECT_ROOT / "data" / "docs"

        @property
        def sqlalchemy_url(self) -> str:
            if self.database_url:
                return self.database_url
            return (
                f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )

        @property
        def cors_origins_list(self) -> list[str]:
            return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

        @property
        def has_valid_openai_key(self) -> bool:
            key = (self.openai_api_key or "").strip()
            return bool(key) and not key.startswith("your_")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached backend Settings singleton."""
    return Settings()
