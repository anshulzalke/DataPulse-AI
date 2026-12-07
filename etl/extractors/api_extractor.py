"""REST API extractor with tenacity retries and mock product catalog fallback."""

from __future__ import annotations

from typing import Any

import pandas as pd
import requests

from etl.config import get_config
from etl.utils.logger import get_logger

logger = get_logger(__name__)

try:
    from tenacity import (
        retry,
        retry_if_exception_type,
        stop_after_attempt,
        wait_exponential,
    )
except ImportError:  # pragma: no cover - lightweight fallback when tenacity is absent
    import time
    from functools import wraps

    def retry(*, stop=None, wait=None, retry=None, reraise=True):  # type: ignore[no-redef]
        max_attempts = getattr(stop, "max_attempt_number", 3)

        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                last_exc = None
                for attempt in range(1, max_attempts + 1):
                    try:
                        return func(*args, **kwargs)
                    except Exception as exc:  # noqa: BLE001
                        last_exc = exc
                        if attempt < max_attempts:
                            time.sleep(min(2 ** (attempt - 1), 4))
                if reraise and last_exc is not None:
                    raise last_exc
                return None

            return wrapper

        return decorator

    def stop_after_attempt(n: int):  # type: ignore[no-redef]
        class _Stop:
            max_attempt_number = n

        return _Stop()

    def wait_exponential(**kwargs):  # type: ignore[no-redef]
        return kwargs

    def retry_if_exception_type(*args):  # type: ignore[no-redef]
        return args


MOCK_PRODUCT_CATALOG: list[dict[str, Any]] = [
    {"product_id": "PROD-001", "sku": "SKU-EL-1001", "product_name": "ProBook Ultra 15 Laptop", "category": "Electronics", "sub_category": "Laptops", "brand": "ApexTech", "unit_cost": 890.00, "unit_price": 1299.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-002", "sku": "SKU-EL-1002", "product_name": "AeroTab Pro 12 Tablet", "category": "Electronics", "sub_category": "Tablets", "brand": "ApexTech", "unit_cost": 580.00, "unit_price": 899.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-003", "sku": "SKU-EL-1003", "product_name": "StudioView 27 4K Monitor", "category": "Electronics", "sub_category": "Monitors", "brand": "Lumina", "unit_cost": 210.00, "unit_price": 349.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-004", "sku": "SKU-AC-2001", "product_name": "Pulse ANC Wireless Headphones", "category": "Accessories", "sub_category": "Audio", "brand": "SoundWave", "unit_cost": 95.00, "unit_price": 199.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-005", "sku": "SKU-AC-2002", "product_name": "TactilePro Mechanical Keyboard", "category": "Accessories", "sub_category": "Peripherals", "brand": "KeyForge", "unit_cost": 38.00, "unit_price": 79.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-006", "sku": "SKU-OH-3001", "product_name": "ErgoFlex Executive Chair", "category": "Office Hardware", "sub_category": "Furniture", "brand": "ErgoWorks", "unit_cost": 275.00, "unit_price": 499.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-007", "sku": "SKU-OH-3002", "product_name": "SmartDock Thunderbolt Hub", "category": "Office Hardware", "sub_category": "Docking", "brand": "ApexTech", "unit_cost": 120.00, "unit_price": 249.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-008", "sku": "SKU-AC-2003", "product_name": "GlidePrecision Wireless Mouse", "category": "Accessories", "sub_category": "Peripherals", "brand": "KeyForge", "unit_cost": 62.00, "unit_price": 149.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-009", "sku": "SKU-AC-2004", "product_name": "GaN 100W Multi-Port Charger", "category": "Accessories", "sub_category": "Power", "brand": "VoltCore", "unit_cost": 24.00, "unit_price": 59.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-010", "sku": "SKU-AC-2005", "product_name": "Armored Sleeve 15-Inch", "category": "Accessories", "sub_category": "Cases", "brand": "NomadGear", "unit_cost": 14.00, "unit_price": 39.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-011", "sku": "SKU-SW-4001", "product_name": "DataPulse Enterprise Suite (Annual)", "category": "Software & SaaS", "sub_category": "Analytics", "brand": "DataPulse", "unit_cost": 480.00, "unit_price": 2400.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-012", "sku": "SKU-SW-4002", "product_name": "CloudShield Security Pro", "category": "Software & SaaS", "sub_category": "Security", "brand": "SecurEdge", "unit_cost": 240.00, "unit_price": 1200.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-013", "sku": "SKU-CL-5001", "product_name": "VectorScale Managed Cluster", "category": "Cloud Services", "sub_category": "Databases", "brand": "DataPulse", "unit_cost": 180.00, "unit_price": 600.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-014", "sku": "SKU-SW-4003", "product_name": "FlowSync ETL Connector Pack", "category": "Software & SaaS", "sub_category": "Integration", "brand": "DataPulse", "unit_cost": 65.00, "unit_price": 299.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-015", "sku": "SKU-OH-3003", "product_name": "ConferenceCam 4K Pro", "category": "Office Hardware", "sub_category": "Video", "brand": "Lumina", "unit_cost": 230.00, "unit_price": 450.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-016", "sku": "SKU-AC-2006", "product_name": "NVMe Portable SSD 2TB", "category": "Accessories", "sub_category": "Storage", "brand": "VoltCore", "unit_cost": 72.00, "unit_price": 129.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-017", "sku": "SKU-CL-5002", "product_name": "EdgeCache CDN Bandwidth Pack", "category": "Cloud Services", "sub_category": "Networking", "brand": "SecurEdge", "unit_cost": 28.00, "unit_price": 89.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-018", "sku": "SKU-EL-1004", "product_name": "MeshWiFi 6E Dual Router", "category": "Electronics", "sub_category": "Networking", "brand": "NetPulse", "unit_cost": 96.00, "unit_price": 179.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-019", "sku": "SKU-CL-5003", "product_name": "GPU Inference Node Reserve", "category": "Cloud Services", "sub_category": "Compute", "brand": "DataPulse", "unit_cost": 410.00, "unit_price": 999.00, "currency": "USD", "is_active": True},
    {"product_id": "PROD-020", "sku": "SKU-OH-3004", "product_name": "DeskRise Dual Monitor Arm", "category": "Office Hardware", "sub_category": "Furniture", "brand": "ErgoWorks", "unit_cost": 74.00, "unit_price": 159.00, "currency": "USD", "is_active": True},
]


class APIExtractor:
    """Fetches product catalog data from a REST API with retries and mock fallback."""

    def __init__(
        self,
        api_url: str | None = None,
        timeout_seconds: float | None = None,
        use_mock_fallback: bool = True,
    ) -> None:
        cfg = get_config()
        self.api_url = api_url if api_url is not None else cfg.product_api_url
        self.timeout_seconds = timeout_seconds or cfg.api_timeout_seconds
        self.use_mock_fallback = use_mock_fallback

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=True,
    )
    def _fetch_from_api(self) -> list[dict[str, Any]]:
        """Execute HTTP GET against the product catalog endpoint with exponential backoff."""
        logger.info("Requesting product catalog from API: %s", self.api_url)
        response = requests.get(self.api_url, timeout=self.timeout_seconds)
        response.raise_for_status()
        payload = response.json()

        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in ("products", "data", "items", "results"):
                if isinstance(payload.get(key), list):
                    return payload[key]
        raise ValueError("API response did not contain a valid product list")

    def extract(self, batch_id: str | None = None) -> pd.DataFrame:
        """Return product catalog DataFrame from live API or mock fallback."""
        records: list[dict[str, Any]]
        source_system = "api"

        if self.api_url:
            try:
                records = self._fetch_from_api()
                logger.info("Extracted %d products from live API", len(records))
            except Exception as exc:  # noqa: BLE001
                if not self.use_mock_fallback:
                    raise
                logger.warning(
                    "Product API request failed (%s); falling back to mock product catalog",
                    exc,
                )
                records = [dict(item) for item in MOCK_PRODUCT_CATALOG]
                source_system = "api_mock_fallback"
        else:
            if not self.use_mock_fallback:
                raise ValueError("PRODUCT_API_URL is not configured and mock fallback is disabled")
            logger.info("PRODUCT_API_URL not set; using built-in mock product catalog")
            records = [dict(item) for item in MOCK_PRODUCT_CATALOG]
            source_system = "api_mock_fallback"

        df = pd.DataFrame(records)
        if not df.empty:
            df["source_system"] = source_system
            if batch_id is not None:
                df["batch_id"] = batch_id
        return df
