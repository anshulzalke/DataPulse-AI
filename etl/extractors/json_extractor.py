"""JSON extractor for customer and semi-structured feeds."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from etl.config import get_config
from etl.utils.logger import get_logger

logger = get_logger(__name__)


class JSONExtractor:
    """Extracts records from JSON files into a normalized pandas DataFrame."""

    def __init__(self, file_path: str | Path | None = None, source_system: str = "json") -> None:
        self.file_path = Path(file_path or get_config().customers_json_path)
        self.source_system = source_system

    @staticmethod
    def _unwrap_records(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in ("records", "customers", "data", "items"):
                if isinstance(payload.get(key), list):
                    return payload[key]
            return [payload]
        raise ValueError(f"Unsupported JSON payload structure: {type(payload).__name__}")

    def extract(self, batch_id: str | None = None) -> pd.DataFrame:
        """Load JSON records and return a DataFrame with provenance metadata."""
        if not self.file_path.exists():
            raise FileNotFoundError(f"JSON source file not found: {self.file_path}")

        logger.info("Extracting JSON data from %s", self.file_path)
        raw_text = self.file_path.read_text(encoding="utf-8")
        payload = json.loads(raw_text)
        records = self._unwrap_records(payload)

        df = pd.DataFrame(records)
        if not df.empty:
            df.columns = [str(col).strip() for col in df.columns]
            if "source_system" not in df.columns:
                df["source_system"] = self.source_system
            if batch_id is not None:
                df["batch_id"] = batch_id

        logger.info("Extracted %d records from %s", len(df), self.file_path.name)
        return df
