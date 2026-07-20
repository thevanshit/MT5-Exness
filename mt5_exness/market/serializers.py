"""Market data serialization utilities — numpy to native Python type conversion."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np


def _to_native(obj: Any) -> Any:
    """Convert numpy types to native Python types for JSON serialization.

    Args:
        obj: Value to convert (could be numpy type).

    Returns:
        Native Python type (int, float, bool, str, list).
    """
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

    Args:
        timestamp: Unix timestamp (int/float/numpy) or datetime.

    Returns:
        ISO 8601 formatted string.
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


def _symbol_info_to_dict(info: Any) -> dict[str, Any]:
    """Convert MT5 symbol info named tuple to JSON-compatible dict.

    Args:
        info: mt5.symbol_info() result (named tuple).

    Returns:
        Dict with native Python types.
    """
    if info is None:
        return {}

    return {
        "name": _to_native(info.name),
        "description": _to_native(getattr(info, "description", "")),
        "path": _to_native(getattr(info, "path", "")),
        "currency_base": _to_native(getattr(info, "currency_base", "")),
        "currency_profit": _to_native(getattr(info, "currency_profit", "")),
        "currency_margin": _to_native(getattr(info, "currency_margin", "")),
        "digits": _to_native(info.digits),
        "point": _to_native(info.point),
        "trade_mode": _to_native(getattr(info, "trade_mode", 0)),
        "spread": _to_native(getattr(info, "spread", 0)),
        "spread_float": _to_native(getattr(info, "spread_float", False)),
        "contract_size": _to_native(getattr(info, "contract_size", 0)),
        "trade_calc_mode": _to_native(getattr(info, "trade_calc_mode", 0)),
        "min_volume": _to_native(getattr(info, "volume_min", 0.01)),
        "max_volume": _to_native(getattr(info, "volume_max", 100.0)),
        "volume_step": _to_native(getattr(info, "volume_step", 0.01)),
        "margin_initial": _to_native(getattr(info, "margin_initial", 0)),
        "margin_maintenance": _to_native(getattr(info, "margin_maintenance", 0)),
        "bid": _to_native(getattr(info, "bid", 0.0)),
        "ask": _to_native(getattr(info, "ask", 0.0)),
        "high": _to_native(getattr(info, "high", 0.0)),
        "low": _to_native(getattr(info, "low", 0.0)),
        "volume": _to_native(getattr(info, "volume", 0)),
        "time": _ts_to_iso(getattr(info, "time", 0)),
        "expiration_time": _ts_to_iso(getattr(info, "expiration_time", 0)),
        "swap_long": _to_native(getattr(info, "swap_long", 0.0)),
        "swap_short": _to_native(getattr(info, "swap_short", 0.0)),
        "swap_mode": _to_native(getattr(info, "swap_mode", 0)),
        "swap_rollover3days": _to_native(getattr(info, "swap_rollover3days", 0)),
        "margin_hedged": _to_native(getattr(info, "margin_hedged", 0)),
        "price_change": _to_native(getattr(info, "price_change", 0.0)),
        "order_gtc_mode": _to_native(getattr(info, "order_gtc_mode", 0)),
        "order_mode": _to_native(getattr(info, "order_mode", 0)),
        "fill_mode": _to_native(getattr(info, "fill_mode", 0)),
        "starting": _to_native(getattr(info, "starting", 0)),
        "start_time": _ts_to_iso(getattr(info, "start_time", 0)),
        "expiration": _to_native(getattr(info, "expiration", 0)),
        "trade_tick_value": _to_native(getattr(info, "trade_tick_value", 0.0)),
        "trade_tick_value_profit": _to_native(getattr(info, "trade_tick_value_profit", 0.0)),
        "trade_accrued_interest": _to_native(getattr(info, "trade_accrued_interest", 0.0)),
        "trade_face_value": _to_native(getattr(info, "trade_face_value", 0.0)),
        "trade_liquidity_rate": _to_native(getattr(info, "trade_liquidity_rate", 0.0)),
        "volume_limit": _to_native(getattr(info, "volume_limit", 0)),
    }


def _rate_to_dict(rate: Any) -> dict[str, Any]:
    """Convert MT5 rate named tuple to JSON-compatible dict.

    Args:
        rate: mt5.copy_rates_*() result row (named tuple).

    Returns:
        Dict with native types including ISO time.
    """
    if rate is None:
        return {}

    return {
        "time": _ts_to_iso(rate.time),
        "open": float(_to_native(rate.open)),
        "high": float(_to_native(rate.high)),
        "low": float(_to_native(rate.low)),
        "close": float(_to_native(rate.close)),
        "tick_volume": int(_to_native(getattr(rate, "tick_volume", 0))),
        "spread": int(_to_native(getattr(rate, "spread", 0))),
        "real_volume": int(_to_native(getattr(rate, "real_volume", 0))),
    }


def _tick_to_dict(tick: Any) -> dict[str, Any]:
    """Convert MT5 tick named tuple to JSON-compatible dict.

    Args:
        tick: mt5.symbol_info_tick() or copy_ticks_*() result.

    Returns:
        Dict with native types including ISO time.
    """
    if tick is None:
        return {}

    return {
        "time": _ts_to_iso(tick.time),
        "bid": float(_to_native(tick.bid)),
        "ask": float(_to_native(tick.ask)),
        "last": float(_to_native(getattr(tick, "last", 0.0))),
        "volume": float(_to_native(getattr(tick, "volume", 0.0))),
        "time_msc": _ts_to_iso(getattr(tick, "time_msc", 0)),
        "flags": int(_to_native(getattr(tick, "flags", 0))),
        "volume_real": float(_to_native(getattr(tick, "volume_real", 0.0))),
    }
