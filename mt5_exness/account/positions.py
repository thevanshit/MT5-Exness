"""MT5 open positions retrieval."""

from __future__ import annotations

from typing import Any

import MetaTrader5 as mt5

from mt5_exness.exceptions import MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.account.serializers import _to_native, _ts_to_iso

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_positions(symbol: str | None = None) -> list[dict[str, Any]]:
    """Get all open positions, optionally filtered by symbol.

    Args:
        symbol: Optional symbol filter (e.g., 'EURUSD').
                Handles Exness suffixes automatically.

    Returns:
        List of position dicts.
    """
    if symbol:
        positions = mt5.positions_get(symbol=symbol)
        # If not found, try with Exness suffixes
        if positions is None:
            from mt5_exness.config import get_settings

            for suffix in get_settings().symbols_suffixes:
                if not suffix:
                    continue
                positions = mt5.positions_get(symbol=f"{symbol}{suffix}")
                if positions is not None:
                    break
    else:
        positions = mt5.positions_get()

    if positions is None:
        return []

    return [_position_to_dict(p) for p in positions]


@safe_mt5_operation(error_type=MarketDataError)
def get_position(ticket: int) -> dict[str, Any] | None:
    """Get a specific position by ticket number.

    Args:
        ticket: Position ticket number.

    Returns:
        Position dict or None if not found.
    """
    positions = mt5.positions_get(ticket=ticket)
    if positions is None or len(positions) == 0:
        return None
    return _position_to_dict(positions[0])


def _position_to_dict(pos: Any) -> dict[str, Any]:
    """Convert MT5 position named tuple to JSON-compatible dict."""
    return {
        "ticket": int(_to_native(pos.ticket)),
        "symbol": str(_to_native(pos.symbol)),
        "magic": int(_to_native(getattr(pos, "magic", 0))),
        "identifier": int(_to_native(getattr(pos, "identifier", 0))),
        "time": _ts_to_iso(pos.time),
        "time_msc": _ts_to_iso(getattr(pos, "time_msc", 0)),
        "time_update": _ts_to_iso(getattr(pos, "time_update", 0)),
        "time_update_msc": _ts_to_iso(getattr(pos, "time_update_msc", 0)),
        "type": int(_to_native(pos.type)),
        "type_str": "buy" if int(_to_native(pos.type)) == 0 else "sell",
        "volume": float(_to_native(pos.volume)),
        "price_open": float(_to_native(pos.price_open)),
        "sl": float(_to_native(getattr(pos, "sl", 0.0))),
        "tp": float(_to_native(getattr(pos, "tp", 0.0))),
        "price_current": float(_to_native(pos.price_current)),
        "commission": float(_to_native(getattr(pos, "commission", 0.0))),
        "swap": float(_to_native(getattr(pos, "swap", 0.0))),
        "profit": float(_to_native(pos.profit)),
        "comment": str(_to_native(getattr(pos, "comment", ""))),
        "external_id": str(_to_native(getattr(pos, "external_id", ""))),
    }
