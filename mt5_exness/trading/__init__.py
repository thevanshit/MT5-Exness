"""Trading engine for MT5-Exness automation.

Provides order placement (market/pending), position management
(close, modify), order validation, risk management, and
position sizing calculations.
"""

from mt5_exness.trading.orders import (
    place_market_order,
    place_pending_order,
    modify_position,
    modify_order,
    cancel_order,
)
from mt5_exness.trading.positions import (
    close_position,
    close_positions_by_symbol,
    close_all_positions,
    close_position_partial,
)
from mt5_exness.trading.validation import (
    validate_order,
    check_margin,
    check_daily_loss,
)
from mt5_exness.trading.risk import (
    calculate_position_size,
    calculate_pips_value,
    calculate_risk_reward,
    get_account_risk_metrics,
)

__all__ = [
    "place_market_order",
    "place_pending_order",
    "modify_position",
    "modify_order",
    "cancel_order",
    "close_position",
    "close_positions_by_symbol",
    "close_all_positions",
    "close_position_partial",
    "validate_order",
    "check_margin",
    "check_daily_loss",
    "calculate_position_size",
    "calculate_pips_value",
    "calculate_risk_reward",
    "get_account_risk_metrics",
]
