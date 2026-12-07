"""PostgreSQL database connector built on SQLAlchemy."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from etl.config import get_config
from etl.utils.logger import get_logger

logger = get_logger(__name__)


class DatabaseConnector:
    """Manages SQLAlchemy engine creation, transactional connections, and queries."""

    def __init__(self, database_url: str | None = None, echo: bool = False) -> None:
        self.database_url = database_url or get_config().sqlalchemy_url
        self.echo = echo
        self._engine: Engine | None = None

    @property
    def engine(self) -> Engine:
        """Lazily initialize and return the SQLAlchemy engine."""
        if self._engine is None:
            self._engine = create_engine(
                self.database_url,
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
                echo=self.echo,
                future=True,
            )
        return self._engine

    @contextmanager
    def connection(self) -> Iterator[Connection]:
        """Yield a transactional SQLAlchemy connection with automatic commit/rollback."""
        with self.engine.begin() as conn:
            yield conn

    def health_check(self) -> bool:
        """Verify database connectivity with a lightweight SELECT 1 probe."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:  # noqa: BLE001
            logger.error("Database health check failed: %s", exc)
            return False

    def execute(self, query: str, params: dict[str, Any] | None = None) -> Any:
        """Execute a SQL statement inside a transaction and return the result proxy."""
        with self.connection() as conn:
            return conn.execute(text(query), params or {})

    def fetch_dataframe(
        self, query: str, params: dict[str, Any] | None = None
    ) -> pd.DataFrame:
        """Execute a read query and return results as a pandas DataFrame."""
        with self.engine.connect() as conn:
            return pd.read_sql_query(text(query), conn, params=params or {})

    def dispose(self) -> None:
        """Close all pooled database connections."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
