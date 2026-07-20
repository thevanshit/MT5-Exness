"""MT5 rate/candlestick data fetching."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import MetaTrader5 as mt5

from mt5_exness.config import Timeframe
from mt5_exness.exceptions import MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.market.serializers import _rate_to_dict

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_rates(
    symbol: str,
    timeframe: Timeframe | int = Timeframe.H1,
    count: int = 100,
) -> list[dict[str, Any]]:
    """Fetch candlestick/rate data for a symbol.

    Wraps ``mt5.copy_rates_from_pos()``.

    Args:
        symbol: Symbol name (e.g., 'EURUSD').
        timeframe: Timeframe enum value or int.
        count: Number of candles to fetch (default 100, max 1000 per call).

    Returns:
        List of rate dicts with keys: time, open, high, low, close,
        tick_volume, spread, real_volume.

    Raises:
        MarketDataError: If symbol not found or data fetch fails.
    """
    tf = int(timeframe)

    # Ensure symbol is selected in MarketWatch
    mt5.symbol_select(symbol, True)

    rates = mt5.copy_rates_from_pos(symbol, tf, 0, count)

    if rates is None:
        error = mt5.last_error()
        raise MarketDataError(
            message=f"Failed to get rates for {symbol}",
            details={
                "symbol": symbol,
                "timeframe": tf,
                "count": count,
                "error": str(error) if error else None,
            },
        )

    return [_rate_to_dict(r) for r in rates]


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_rates_range(
    symbol: str,
    timeframe: Timeframe | int = Timeframe.H1,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list[dict[str, Any]]:
    """Fetch candlestick data within a date range.

    Wraps ``mt5.copy_rates_range()``.

    Args:
        symbol: Symbol name.
        timeframe: Timeframe enum value.
        date_from: Start date (default: 30 days ago).
        date_to: End date (default: now).

    Returns:
        List of rate dicts.
    """
    tf = int(timeframe)

    if date_from is None:
        date_from = datetime.now() - timedelta(days=30)
    if date_to is None:
        date_to = datetime.now()

    mt5.symbol_select(symbol, True)

    rates = mt5.copy_rates_range(symbol, tf, date_from, date_to)

    if rates is None:
        error = mt5.last_error()
        raise MarketDataError(
            message=f"Failed to get rates range for {symbol}",
            details={
                "symbol": symbol,
                "timeframe": tf,
                "date_from": str(date_from),
                "date_to": str(date_to),
                "error": str(error) if error else None,
            },
        )

    return [_rate_to_dict(r) for r in rates]


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_rates_since(
    symbol: str,
    timeframe: Timeframe | int = Timeframe.H1,
    from_pos: int = 0,
    count: int = 100,
) -> list[dict[str, Any]]:
    """Fetch candlestick data from a specific position.

    Args:
        symbol: Symbol name.
        timeframe: Timeframe enum value.
        from_pos: Starting position (0 = most recent).
        count: Number of candles.

    Returns:
        List of rate dicts.
    """
    tf = int(timeframe)
    mt5.symbol_select(symbol, True)

    rates = mt5.copy_rates_from_pos(symbol, tf, from_pos, count)

    if rates is None:
        error = mt5.last_error()
        raise MarketDataError(
            message=f"Failed to get rates for {symbol} from position {from_pos}",
            details={
                "symbol": symbol,
                "timeframe": tf,
                "from_pos": from_pos,
                "count": count,
                "error": str(error) if error else None,
            },
        )

    return [_rate_to_dict(r) for r in rates]
