"""Trading data serialization utilities."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np


def _to_native(obj: Any) -> Any:
    """Convert numpy types to native Python types for JSON serialization."""
    if obj is None:
        return None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    elif isinstance(obj, (np.floating,)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, (np.datetime64,)):
        return str(obj)
    return obj


def _ts_to_iso(timestamp: Any) -> str:
    """Convert timestamp to ISO 8601 datetime string."""
    if isinstance(timestamp, (int, float, np.integer, np.floating)):
        return datetime.fromtimestamp(int(timestamp)).isoformat() if timestamp > 0 else ""
    return str(timestamp) if timestamp else ""
