"""Configuration schema types for MT5-Exness automation.

Defines enums and type constants used across the configuration
and trading modules for type-safe MT5 interaction.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Final


class Timeframe(IntEnum):
    """MT5 timeframe constants mapped to human-readable names.

    Values correspond to MetaTrader 5's internal timeframe constants.
    """

    M1 = 1
    M5 = 5
    M15 = 15
    M30 = 30
    H1 = 60
    H4 = 240
    D1 = 1440
    W1 = 10080
    MN1 = 43200


EXNESS_SERVER_SUFFIXES: Final[dict[str, str]] = {
    "real": "Exness-MT5Real",
    "cent": "Exness-MT5Cent",
    "demo": "Exness-MT5Demo",
    "trial": "Exness-MT5Trial",
}

ORDER_TYPE_NAMES: Final[dict[int, str]] = {
    0: "buy",
    1: "sell",
    2: "buy_limit",
    3: "sell_limit",
    4: "buy_stop",
    5: "sell_stop",
}

ORDER_TYPE_MAP: Final[dict[str, int]] = {
    "buy": 0,
    "sell": 1,
    "buy_limit": 2,
    "sell_limit": 3,
    "buy_stop": 4,
    "sell_stop": 5,
}

TRADE_ACTION_MAP: Final[dict[str, int]] = {
    "deal": 1,
    "pending": 5,
    "sl_tp": 6,
    "modify": 7,
    "remove": 8,
}
