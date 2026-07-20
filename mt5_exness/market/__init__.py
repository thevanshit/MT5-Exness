"""Market data module for MT5-Exness automation.

Provides real-time and historical market data access:
symbol information, candlestick/rate data, and tick data.
All data returned as JSON-serializable Python dicts with
numpy types converted to native Python types.
"""

from mt5_exness.market.rates import get_rates, get_rates_range, get_rates_since
from mt5_exness.market.symbols import (
    get_symbol_info,
    get_symbols,
    get_watchlist_symbols,
    select_symbol,
)
from mt5_exness.market.ticks import get_tick, get_ticks_from, get_ticks_range

__all__ = [
    "get_symbols",
    "get_symbol_info",
    "get_watchlist_symbols",
    "select_symbol",
    "get_rates",
    "get_rates_range",
    "get_rates_since",
    "get_tick",
    "get_ticks_from",
    "get_ticks_range",
]
