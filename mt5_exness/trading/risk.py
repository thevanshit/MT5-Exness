"""Risk management utilities for MT5-Exness trading."""

from __future__ import annotations

from typing import Any

import MetaTrader5 as mt5

from mt5_exness.config import get_settings
from mt5_exness.logging import get_logger
from mt5_exness.exceptions import ValidationError

logger = get_logger(__name__)


def calculate_position_size(
    symbol: str,
    risk_percent: float | None = None,
    stop_loss_points: int | None = None,
) -> float:
    """Calculate position size based on risk percentage.

    Uses Kelly-like sizing based on account balance and risk per trade.

    Args:
        symbol: Symbol name.
        risk_percent: Risk per trade as percentage of balance (default: from config).
        stop_loss_points: Stop loss in points.

    Returns:
        Position size in lots.

    Raises:
        ValidationError: If calculation fails.
    """
    settings = get_settings()
    risk = risk_percent or settings.trading_risk_per_trade

    account_info = mt5.account_info()
    if account_info is None:
        raise ValidationError("Cannot calculate position size — not connected")

    symbol_info = mt5.symbol_info(symbol)
    if symbol_info is None:
        raise ValidationError(f"Symbol {symbol} not found")

    balance = account_info.balance
    risk_amount = balance * (risk / 100.0)

    if stop_loss_points and symbol_info.trade_tick_value:
        tick_value = symbol_info.trade_tick_value
        tick_size = symbol_info.point
        sl_value = stop_loss_points * tick_size * tick_value * symbol_info.contract_size
        if sl_value > 0:
            size = risk_amount / sl_value
        else:
            size = 0.01
    else:
        # Default to minimum lot if no SL specified
        size = symbol_info.volume_min

    # Clamp to min/max
    size = max(size, symbol_info.volume_min)
    size = min(size, symbol_info.volume_max)

    # Round to volume step
    vol_step = symbol_info.volume_step
    if vol_step > 0:
        size = round(size / vol_step) * vol_step

    logger.info(
        "Calculated position size",
        symbol=symbol,
        risk_percent=risk,
        risk_amount=risk_amount,
        balance=balance,
        position_size=size,
    )

    return size


def calculate_pips_value(symbol: str, volume: float) -> float:
    """Calculate the monetary value of one pip for a given symbol and volume.

    Args:
        symbol: Symbol name.
        volume: Volume in lots.

    Returns:
        Pip value in account currency.
    """
    symbol_info = mt5.symbol_info(symbol)
    if symbol_info is None:
        return 0.0

    tick_value = symbol_info.trade_tick_value

    # One pip = 10 points for most symbols (or 1 point for indices)
    pip_value = tick_value * volume

    logger.debug(
        "Pip value calculated",
        symbol=symbol,
        volume=volume,
        pip_value=pip_value,
        digits=symbol_info.digits,
    )

    return float(pip_value)


def calculate_risk_reward(
    entry_price: float,
    stop_loss: float,
    take_profit: float,
) -> dict[str, float]:
    """Calculate risk/reward ratio for a trade.

    Args:
        entry_price: Entry price.
        stop_loss: Stop loss price.
        take_profit: Take profit price.

    Returns:
        Dict with risk, reward, ratio fields.
    """
    risk = abs(entry_price - stop_loss)
    reward = abs(take_profit - entry_price)

    if risk == 0:
        ratio = float('inf')
    else:
        ratio = reward / risk

    return {
        "risk": float(risk),
        "reward": float(reward),
        "ratio": float(ratio),
    }


def get_account_risk_metrics() -> dict[str, Any]:
    """Get comprehensive risk metrics for the account.

    Returns:
        Dict with risk metrics.
    """
    account = mt5.account_info()
    positions = mt5.positions_get()

    if account is None:
        return {}

    total_profit = 0.0
    total_volume = 0.0
    position_count = 0

    if positions:
        position_count = len(positions)
        for pos in positions:
            total_profit += pos.profit
            total_volume += pos.volume

    margin_level = account.margin_level if account.margin > 0 else 0.0

    return {
        "balance": float(account.balance),
        "equity": float(account.equity),
        "margin": float(account.margin),
        "free_margin": float(account.margin_free),
        "margin_level": float(margin_level),
        "open_positions": position_count,
        "total_volume": float(total_volume),
        "total_profit": float(total_profit),
        "leverage": int(account.leverage),
        "currency": str(account.currency),
    }
