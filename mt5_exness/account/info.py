"""MT5 account information retrieval."""

from __future__ import annotations

from typing import Any

import MetaTrader5 as mt5

from mt5_exness.exceptions import ConnectionError, MarketDataError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.account.serializers import _to_native

logger = get_logger(__name__)


@safe_mt5_operation(error_type=MarketDataError)
def get_account_info() -> dict[str, Any]:
    """Get account information from MT5.

    Returns account details including balance, equity, margin,
    leverage, server, and currency.

    Returns:
        Dict with account info fields.

    Raises:
        ConnectionError: If not connected to MT5.
    """
    info = mt5.account_info()
    if info is None:
        error = mt5.last_error()
        raise ConnectionError(
            message="Not connected to MT5 — cannot get account info",
            details={"error": str(error)} if error else None,
        )

    return {
        "login": int(_to_native(info.login)),
        "name": str(_to_native(info.name)),
        "server": str(_to_native(info.server)),
        "currency": str(_to_native(info.currency)),
        "company": str(_to_native(getattr(info, "company", ""))),
        "balance": float(_to_native(info.balance)),
        "equity": float(_to_native(info.equity)),
        "margin": float(_to_native(info.margin)),
        "margin_free": float(_to_native(info.margin_free)),
        "margin_level": float(_to_native(info.margin_level)),
        "margin_so_call": float(_to_native(getattr(info, "margin_so_call", 0.0))),
        "margin_so_so": float(_to_native(getattr(info, "margin_so_so", 0.0))),
        "margin_mode": int(_to_native(getattr(info, "margin_mode", 0))),
        "trade_mode": int(_to_native(getattr(info, "trade_mode", 0))),
        "leverage": int(_to_native(info.leverage)),
        "limit_orders": int(_to_native(getattr(info, "limit_orders", 0))),
        "profit": float(_to_native(getattr(info, "profit", 0.0))),
        "credit": float(_to_native(getattr(info, "credit", 0.0))),
        "fifo_close": bool(_to_native(getattr(info, "fifo_close", False))),
    }
