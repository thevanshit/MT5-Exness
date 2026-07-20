"""MT5 account history retrieval — deals and orders history."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import MetaTrader5 as mt5

from mt5_exness.exceptions import MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.account.serializers import _to_native, _ts_to_iso

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_history(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list[dict[str, Any]]:
    """Get deal history within a date range.

    Wraps mt5.history_deals_get().

    Args:
        date_from: Start date (default: 7 days ago).
        date_to: End date (default: now).

    Returns:
        List of deal dicts.
    """
    if date_from is None:
        date_from = datetime.now() - timedelta(days=7)
    if date_to is None:
        date_to = datetime.now()

    deals = mt5.history_deals_get(date_from, date_to)

    if deals is None:
        error = mt5.last_error()
        logger.warning("Failed to get deal history", error=error)
        return []

    return [_deal_to_dict(d) for d in deals]


@safe_mt5_operation(error_type=MarketDataError, default_return=[])
def get_orders_history(
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list[dict[str, Any]]:
    """Get order history within a date range.

    Wraps mt5.history_orders_get().

    Args:
        date_from: Start date (default: 7 days ago).
        date_to: End date (default: now).

    Returns:
        List of historical order dicts.
    """
    if date_from is None:
        date_from = datetime.now() - timedelta(days=7)
    if date_to is None:
        date_to = datetime.now()

    orders = mt5.history_orders_get(date_from, date_to)

    if orders is None:
        error = mt5.last_error()
        logger.warning("Failed to get order history", error=error)
        return []

    return [_hist_order_to_dict(o) for o in orders]


# Deal type mappings
_DEAL_TYPES = {
    0: "buy",
    1: "sell",
    2: "deposit",
    3: "withdrawal",
    4: "credit_in",
    5: "credit_out",
    6: "interest",
    7: "dividend",
    8: "commission",
    9: "swap",
    10: "tax",
    11: "correction",
    12: "bonus",
    13: "commission_daily",
    14: "commission_monthly",
    15: "commission_agent_daily",
    16: "commission_agent_monthly",
    17: "transfer",
    18: "re_buy",
    19: "re_sell",
}

_DEAL_ENTRIES = {
    0: "entry_in",
    1: "entry_out",
    2: "entry_inout",
    3: "entry_out_by",
}

_DEAL_REASONS = {
    0: "client",
    1: "expert",
    2: "dealer",
    3: "signal",
    4: "gift",
    5: "fixed",
    6: "closed",
    7: "split",
    8: "transfer",
    9: "correction",
    10: "re_quote",
    11: "split_long",
    12: "split_short",
    13: "expiration",
    14: "rolling_over",
    15: "vmargin_call",
    16: "vmargin_activation",
}


def _deal_to_dict(deal: Any) -> dict[str, Any]:
    """Convert MT5 deal named tuple to JSON-compatible dict."""
    deal_type = int(_to_native(deal.type))
    deal_entry = int(_to_native(getattr(deal, "entry", 0)))
    deal_reason = int(_to_native(getattr(deal, "reason", 0)))

    return {
        "ticket": int(_to_native(deal.ticket)),
        "order": int(_to_native(deal.order)),
        "symbol": str(_to_native(deal.symbol)),
        "magic": int(_to_native(getattr(deal, "magic", 0))),
        "type": deal_type,
        "type_str": _DEAL_TYPES.get(deal_type, f"unknown_{deal_type}"),
        "entry": deal_entry,
        "entry_str": _DEAL_ENTRIES.get(deal_entry, f"unknown_{deal_entry}"),
        "reason": deal_reason,
        "reason_str": _DEAL_REASONS.get(deal_reason, f"unknown_{deal_reason}"),
        "time": _ts_to_iso(deal.time),
        "time_msc": _ts_to_iso(getattr(deal, "time_msc", 0)),
        "volume": float(_to_native(deal.volume)),
        "price": float(_to_native(deal.price)),
        "commission": float(_to_native(getattr(deal, "commission", 0.0))),
        "swap": float(_to_native(getattr(deal, "swap", 0.0))),
        "profit": float(_to_native(deal.profit)),
        "fee": float(_to_native(getattr(deal, "fee", 0.0))),
        "comment": str(_to_native(getattr(deal, "comment", ""))),
        "external_id": str(_to_native(getattr(deal, "external_id", ""))),
    }


def _hist_order_to_dict(order: Any) -> dict[str, Any]:
    """Convert MT5 historical order named tuple to JSON-compatible dict."""
    order_type = int(_to_native(order.type))
    order_state = int(_to_native(getattr(order, "state", 0)))
    order_reason = int(_to_native(getattr(order, "reason", 0)))

    return {
        "ticket": int(_to_native(order.ticket)),
        "symbol": str(_to_native(order.symbol)),
        "magic": int(_to_native(getattr(order, "magic", 0))),
        "type": order_type,
        "type_str": (
            "buy"
            if order_type in (0,)
            else "sell" if order_type in (1,) else f"pending_{order_type}"
        ),
        "state": order_state,
        "reason": order_reason,
        "time_setup": _ts_to_iso(order.time_setup),
        "time_setup_msc": _ts_to_iso(getattr(order, "time_setup_msc", 0)),
        "time_done": _ts_to_iso(getattr(order, "time_done", 0)),
        "time_done_msc": _ts_to_iso(getattr(order, "time_done_msc", 0)),
        "time_expiration": _ts_to_iso(getattr(order, "time_expiration", 0)),
        "volume_initial": float(_to_native(order.volume_initial)),
        "volume_current": float(_to_native(getattr(order, "volume_current", 0.0))),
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
