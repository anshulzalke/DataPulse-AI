"""CSV extractor for raw sales and tabular files."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from etl.config import get_config
from etl.utils.logger import get_logger

logger = get_logger(__name__)


class CSVExtractor:
    """Extracts tabular records from CSV files into a pandas DataFrame."""

    def __init__(self, file_path: str | Path | None = None, source_system: str = "csv") -> None:
        self.file_path = Path(file_path or get_config().sales_csv_path)
        self.source_system = source_system

    def extract(self, batch_id: str | None = None) -> pd.DataFrame:
        """Read the CSV file as raw string columns for downstream validation."""
        if not self.file_path.exists():
            raise FileNotFoundError(f"CSV source file not found: {self.file_path}")

        logger.info("Extracting CSV data from %s", self.file_path)
        df = pd.read_csv(self.file_path, dtype=str, keep_default_na=True)
        df.columns = [str(col).strip() for col in df.columns]

        if "source_system" not in df.columns:
            df["source_system"] = self.source_system
        if batch_id is not None:
            df["batch_id"] = batch_id

        logger.info("Extracted %d rows from %s", len(df), self.file_path.name)
        return df
