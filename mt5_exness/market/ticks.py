"""MT5 tick data fetching."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import MetaTrader5 as mt5

from mt5_exness.exceptions import MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.market.serializers import _tick_to_dict

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError)
def get_tick(symbol: str) -> dict[str, Any] | None:
    """Get the latest tick for a symbol.

    Wraps ``mt5.symbol_info_tick()``.

    Args:
        symbol: Symbol name.

    Returns:
        Tick dict with keys: time, bid, ask, last, volume, time_msc,
        flags, volume_real, or None if symbol not found.
    """
    mt5.symbol_select(symbol, True)

    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        return None

    return _tick_to_dict(tick)


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_ticks_from(
    symbol: str,
    date_from: datetime | None = None,
    count: int = 1000,
) -> list[dict[str, Any]]:
    """Fetch tick data from a specific date.

    Wraps ``mt5.copy_ticks_from()``.

    Args:
        symbol: Symbol name.
        date_from: Start date (default: 1 hour ago).
        count: Maximum ticks to fetch (default 1000).

    Returns:
        List of tick dicts.
    """
    if date_from is None:
        date_from = datetime.now() - timedelta(hours=1)

    mt5.symbol_select(symbol, True)

    ticks = mt5.copy_ticks_from(symbol, date_from, count)

    if ticks is None:
        error = mt5.last_error()
        raise MarketDataError(
            message=f"Failed to get ticks for {symbol}",
            details={
                "symbol": symbol,
                "date_from": str(date_from),
                "count": count,
                "error": str(error) if error else None,
            },
        )

    return [_tick_to_dict(t) for t in ticks]


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_ticks_range(
    symbol: str,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list[dict[str, Any]]:
    """Fetch tick data within a date range.

    Wraps ``mt5.copy_ticks_range()``.

    Args:
        symbol: Symbol name.
        date_from: Start date (default: 1 hour ago).
        date_to: End date (default: now).

    Returns:
        List of tick dicts.
    """
    if date_from is None:
        date_from = datetime.now() - timedelta(hours=1)
    if date_to is None:
        date_to = datetime.now()

    mt5.symbol_select(symbol, True)

    ticks = mt5.copy_ticks_range(symbol, date_from, date_to)

    if ticks is None:
        error = mt5.last_error()
        raise MarketDataError(
            message=f"Failed to get ticks range for {symbol}",
            details={
                "symbol": symbol,
                "date_from": str(date_from),
                "date_to": str(date_to),
                "error": str(error) if error else None,
            },
        )

    return [_tick_to_dict(t) for t in ticks]
