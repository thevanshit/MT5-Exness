"""Account data serialization utilities — numpy to native Python type conversion."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np


def _to_native(obj: Any) -> Any:
    """Convert numpy types to native Python types for JSON serialization."""
    if obj is None:
        return None
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, (np.datetime64,)):
        return str(obj)
    return obj


def _ts_to_iso(timestamp: Any) -> str:
    """Convert MT5 timestamp to ISO 8601 datetime string.

    Handles both second-based and millisecond-based timestamps
    (MT5 ``time_msc`` fields are in milliseconds).
    """
    if isinstance(timestamp, (int, float, np.integer, np.floating)):
        ts = int(timestamp)
        # Detect milliseconds (> year 5138 in seconds = ~1e11)
        if ts > 1_000_000_000_000:  # > 1e12 → definitely milliseconds
            ts //= 1000
        elif ts > 100_000_000_000:  # > 1e11 → likely milliseconds (year 5138+)
            ts //= 1000
        return datetime.fromtimestamp(ts).isoformat()
    elif isinstance(timestamp, datetime):
        return timestamp.isoformat()
    elif isinstance(timestamp, np.datetime64):
        ts = timestamp.astype("datetime64[s]").astype(int)
        return datetime.fromtimestamp(ts).isoformat()
    return str(timestamp)
