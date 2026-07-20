"""MT5 symbol information and discovery."""

from __future__ import annotations

from typing import Any

import MetaTrader5 as mt5

from mt5_exness.config import get_settings
from mt5_exness.exceptions import MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.market.serializers import _symbol_info_to_dict

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_symbols() -> list[dict[str, Any]]:
    """Get list of all available symbols from MT5.

    Uses configured suffixes to handle Exness naming convention
    (e.g., EURUSD, EURUSD.m, EURUSD.c, etc.).

    Returns:
        List of symbol info dicts.
    """
    symbols = mt5.symbols_get()
    if symbols is None:
        error = mt5.last_error()
        raise MarketDataError(
            message="Failed to get symbols",
            details={"error": str(error)} if error else None,
        )

    return [_symbol_info_to_dict(s) for s in symbols]


@safe_mt5_operation(error_type=MarketDataError)
def get_symbol_info(symbol: str) -> dict[str, Any] | None:
    """Get detailed information for a specific symbol.

    Tries the symbol as-is first, then with each configured suffix.

    Args:
        symbol: Symbol name (e.g., 'EURUSD').

    Returns:
        Symbol info dict, or None if not found.
    """
    # Try as-is first
    info = mt5.symbol_info(symbol)
    if info is not None:
        return _symbol_info_to_dict(info)

    # Try with configured suffixes (Exness naming convention)
    suffixes = get_settings().symbols_suffixes
    for suffix in suffixes:
        if not suffix:
            continue
        candidate = f"{symbol}{suffix}"
        info = mt5.symbol_info(candidate)
        if info is not None:
            return _symbol_info_to_dict(info)

    return None


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_watchlist_symbols() -> list[dict[str, Any]]:
    """Get details for all symbols in the configured watchlist.

    Returns:
        List of symbol info dicts for watchlist symbols.
    """
    watchlist = get_settings().symbols_watchlist
    results: list[dict[str, Any]] = []

    for symbol in watchlist:
        info = get_symbol_info(symbol)
        if info:
            results.append(info)
        else:
            logger.warning("Watchlist symbol not found", symbol=symbol)

    return results


@safe_mt5_operation(error_type=MarketDataError)
def select_symbol(symbol: str, enable: bool = True) -> bool:
    """Enable or disable a symbol in MarketWatch.

    Args:
        symbol: Symbol name.
        enable: True to enable, False to disable.

    Returns:
        True if successful.
    """
    result = mt5.symbol_select(symbol, enable)
    if not result:
        error = mt5.last_error()
        logger.warning(
            "Failed to select symbol",
            symbol=symbol,
            enable=enable,
            error=error,
        )
    return result
