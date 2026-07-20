"""Account management module for MT5-Exness automation.

Provides account information, open positions, pending orders,
and trade history retrieval. All data is returned as
JSON-serializable Python dicts with numpy types converted
to native Python types.
"""

from mt5_exness.account.info import get_account_info
from mt5_exness.account.positions import get_positions, get_position
from mt5_exness.account.orders import get_orders, get_order
from mt5_exness.account.history import get_history, get_orders_history

__all__ = [
    "get_account_info",
    "get_positions",
    "get_position",
    "get_orders",
    "get_order",
    "get_history",
    "get_orders_history",
]
