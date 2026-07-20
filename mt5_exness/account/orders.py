"""MT5 pending orders retrieval."""

from __future__ import annotations

from typing import Any

import MetaTrader5 as mt5

from mt5_exness.exceptions import MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.account.serializers import _to_native, _ts_to_iso

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_orders(symbol: str | None = None) -> list[dict[str, Any]]:
    """Get all pending orders, optionally filtered by symbol.

    Args:
        symbol: Optional symbol filter.

    Returns:
        List of pending order dicts.
    """
    if symbol:
        orders = mt5.orders_get(symbol=symbol)
        if orders is None:
            from mt5_exness.config import get_settings

            for suffix in get_settings().symbols_suffixes:
                if not suffix:
                    continue
                orders = mt5.orders_get(symbol=f"{symbol}{suffix}")
                if orders is not None:
                    break
    else:
        orders = mt5.orders_get()

    if orders is None:
        return []

    return [_order_to_dict(o) for o in orders]


@safe_mt5_operation(error_type=MarketDataError)
def get_order(ticket: int) -> dict[str, Any] | None:
    """Get a specific pending order by ticket.

    Args:
        ticket: Order ticket number.

    Returns:
        Order dict or None if not found.
    """
    orders = mt5.orders_get(ticket=ticket)
    if orders is None or len(orders) == 0:
        return None
    return _order_to_dict(orders[0])


# Map MT5 order type integers to human-readable names
_ORDER_TYPES = {
    0: "buy",
    1: "sell",
    2: "buy_limit",
    3: "sell_limit",
    4: "buy_stop",
    5: "sell_stop",
}

_ORDER_STATES = {
    0: "started",
    1: "placed",
    2: "canceled",
    3: "partial",
    4: "filled",
    5: "rejected",
    6: "expired",
    7: "request_add",
    8: "request_modify",
    9: "request_cancel",
}


def _order_to_dict(order: Any) -> dict[str, Any]:
    """Convert MT5 order named tuple to JSON-compatible dict."""
    order_type = int(_to_native(order.type))
    order_state = int(_to_native(getattr(order, "state", 0)))

    return {
        "ticket": int(_to_native(order.ticket)),
        "symbol": str(_to_native(order.symbol)),
        "magic": int(_to_native(getattr(order, "magic", 0))),
        "identifier": int(_to_native(getattr(order, "identifier", 0))),
        "time_setup": _ts_to_iso(order.time_setup),
        "time_setup_msc": _ts_to_iso(getattr(order, "time_setup_msc", 0)),
        "time_done": _ts_to_iso(getattr(order, "time_done", 0)),
        "time_done_msc": _ts_to_iso(getattr(order, "time_done_msc", 0)),
        "time_expiration": _ts_to_iso(getattr(order, "time_expiration", 0)),
        "type": order_type,
        "type_str": _ORDER_TYPES.get(order_type, f"unknown_{order_type}"),
        "state": order_state,
        "state_str": _ORDER_STATES.get(order_state, f"unknown_{order_state}"),
        "volume_initial": float(_to_native(order.volume_initial)),
        "volume_current": float(_to_native(order.volume_current)),
        "price_open": float(_to_native(order.price_open)),
        "sl": float(_to_native(getattr(order, "sl", 0.0))),
        "tp": float(_to_native(getattr(order, "tp", 0.0))),
        "price_stop_limit": float(_to_native(getattr(order, "price_stop_limit", 0.0))),
        "commission": float(_to_native(getattr(order, "commission", 0.0))),
        "swap": float(_to_native(getattr(order, "swap", 0.0))),
        "profit": float(_to_native(getattr(order, "profit", 0.0))),
        "comment": str(_to_native(getattr(order, "comment", ""))),
        "external_id": str(_to_native(getattr(order, "external_id", ""))),
    }
