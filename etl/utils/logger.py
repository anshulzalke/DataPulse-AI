"""Structured logging utility for the DataPulse AI ETL pipeline."""

from __future__ import annotations

import logging
import sys

from etl.config import get_config


def get_logger(name: str = "datapulse.etl", level: str | None = None) -> logging.Logger:
    """Configure and return a consistent stdout logger without duplicate handlers."""
    logger = logging.getLogger(name)
    resolved_level = (level or get_config().log_level or "INFO").upper()
    logger.setLevel(getattr(logging, resolved_level, logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logger.level)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = False

    return logger
