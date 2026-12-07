"""Configuration settings for the DataPulse AI ETL pipeline."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class ETLConfig(BaseSettings):
        """Typed ETL configuration loaded from environment variables and .env."""

        model_config = SettingsConfigDict(
            env_file=str(PROJECT_ROOT / ".env"),
            env_file_encoding="utf-8",
            extra="ignore",
        )

        # Database
        postgres_user: str = Field(default="datapulse", alias="POSTGRES_USER")
        postgres_password: str = Field(default="datapulse_password", alias="POSTGRES_PASSWORD")
        postgres_db: str = Field(default="datapulse", alias="POSTGRES_DB")
        postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
        postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
        database_url: str | None = Field(default=None, alias="DATABASE_URL")

        # Data paths
        raw_data_dir: Path = Field(default=PROJECT_ROOT / "data" / "raw")
        processed_data_dir: Path = Field(default=PROJECT_ROOT / "data" / "processed")
        sales_csv_path: Path = Field(default=PROJECT_ROOT / "data" / "raw" / "sample_sales.csv")
        customers_json_path: Path = Field(
            default=PROJECT_ROOT / "data" / "raw" / "sample_customers.json"
        )

        # External product catalog API
        product_api_url: str = Field(default="", alias="PRODUCT_API_URL")
        api_timeout_seconds: float = Field(default=10.0, alias="API_TIMEOUT_SECONDS")
        api_max_retries: int = Field(default=3, alias="API_MAX_RETRIES")

        # Data quality thresholds
        max_discount_pct: float = Field(default=0.50, alias="MAX_DISCOUNT_PCT")
        min_quality_score_pct: float = Field(default=80.0, alias="MIN_QUALITY_SCORE_PCT")

        # Logging
        log_level: str = Field(default="INFO", alias="LOG_LEVEL")

        @property
        def sqlalchemy_url(self) -> str:
            """Return the resolved SQLAlchemy database connection string."""
            if self.database_url:
                return self.database_url
            return (
                f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )

except ImportError:  # pragma: no cover - fallback when pydantic-settings is not installed
    from pydantic import BaseModel

    class ETLConfig(BaseModel):  # type: ignore[no-redef]
        """Fallback ETL configuration using os.environ when pydantic-settings is unavailable."""

        postgres_user: str = Field(default_factory=lambda: os.getenv("POSTGRES_USER", "datapulse"))
        postgres_password: str = Field(
            default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "datapulse_password")
        )
        postgres_db: str = Field(default_factory=lambda: os.getenv("POSTGRES_DB", "datapulse"))
        postgres_host: str = Field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
        postgres_port: int = Field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", "5432")))
        database_url: str | None = Field(default_factory=lambda: os.getenv("DATABASE_URL"))

        raw_data_dir: Path = Field(default=PROJECT_ROOT / "data" / "raw")
        processed_data_dir: Path = Field(default=PROJECT_ROOT / "data" / "processed")
        sales_csv_path: Path = Field(default=PROJECT_ROOT / "data" / "raw" / "sample_sales.csv")
        customers_json_path: Path = Field(
            default=PROJECT_ROOT / "data" / "raw" / "sample_customers.json"
        )

        product_api_url: str = Field(default_factory=lambda: os.getenv("PRODUCT_API_URL", ""))
        api_timeout_seconds: float = Field(
            default_factory=lambda: float(os.getenv("API_TIMEOUT_SECONDS", "10.0"))
        )
        api_max_retries: int = Field(
            default_factory=lambda: int(os.getenv("API_MAX_RETRIES", "3"))
        )

        max_discount_pct: float = Field(
            default_factory=lambda: float(os.getenv("MAX_DISCOUNT_PCT", "0.50"))
        )
        min_quality_score_pct: float = Field(
            default_factory=lambda: float(os.getenv("MIN_QUALITY_SCORE_PCT", "80.0"))
        )
        log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))

        @property
        def sqlalchemy_url(self) -> str:
            """Return the resolved SQLAlchemy database connection string."""
            if self.database_url:
                return self.database_url
            return (
                f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )


@lru_cache(maxsize=1)
def get_config() -> ETLConfig:
    """Return a cached singleton ETLConfig instance."""
    return ETLConfig()
