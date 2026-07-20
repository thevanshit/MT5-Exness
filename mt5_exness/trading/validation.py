"""Trade order validation and risk checking."""

from __future__ import annotations


import MetaTrader5 as mt5

from mt5_exness.config import get_settings
from mt5_exness.exceptions import ValidationError
from mt5_exness.logging import get_logger
from mt5_exness.market.symbols import get_symbol_info

logger = get_logger(__name__)


def validate_order(
    symbol: str,
    volume: float,
    side: str,
) -> None:
    """Validate order parameters before submission.

    Checks:
    - Symbol exists and is tradeable
    - Volume is within min/max/step limits
    - Side is valid

    Args:
        symbol: Symbol name.
        volume: Volume in lots.
        side: 'buy' or 'sell'.

    Raises:
        ValidationError: If any parameter is invalid.
    """
    # Validate side
    if side not in ("buy", "sell"):
        raise ValidationError(
            message=f"Invalid side: '{side}'. Must be 'buy' or 'sell'",
            details={"side": side},
        )

    # Validate volume
    if volume <= 0:
        raise ValidationError(
            message=f"Invalid volume: {volume}. Volume must be positive",
            details={"volume": volume},
        )

    # Get symbol info for trade validation
    info = get_symbol_info(symbol)
    if not info:
        raise ValidationError(
            message=f"Symbol '{symbol}' not found or not tradeable",
            details={"symbol": symbol},
        )

    # Check volume limits
    min_vol = float(info.get("volume_min", 0.01))
    max_vol = float(info.get("volume_max", 100.0))
    vol_step = float(info.get("volume_step", 0.01))

    if volume < min_vol:
        raise ValidationError(
            message=f"Volume {volume} is below minimum {min_vol} for {symbol}",
            details={
                "volume": volume,
                "min_volume": min_vol,
                "symbol": symbol,
            },
        )

    if volume > max_vol:
        raise ValidationError(
            message=f"Volume {volume} exceeds maximum {max_vol} for {symbol}",
            details={
                "volume": volume,
                "max_volume": max_vol,
                "symbol": symbol,
            },
        )

    # Check volume step
    remainder = round(volume / vol_step) % 1
    if remainder > 1e-10:
        raise ValidationError(
            message=f"Volume {volume} is not a multiple of step {vol_step} for {symbol}",
            details={
                "volume": volume,
                "volume_step": vol_step,
                "symbol": symbol,
            },
        )


def check_margin(
    symbol: str,
    volume: float,
    side: str,
) -> None:
    """Check if there's enough free margin for the trade.

    Args:
        symbol: Symbol name.
        volume: Volume in lots.
        side: 'buy' or 'sell'.

    Raises:
        ValidationError: If insufficient margin.
    """
    settings = get_settings()

    # Check max positions
    if settings.trading_max_positions > 0:
        positions = mt5.positions_get()
        open_positions = len(positions) if positions else 0
        if open_positions >= settings.trading_max_positions:
            raise ValidationError(
                message=f"Maximum positions ({settings.trading_max_positions}) reached",
                details={
                    "open_positions": open_positions,
                    "max_positions": settings.trading_max_positions,
                },
            )

    # Check max position size
    if settings.trading_max_position_size > 0 and volume > settings.trading_max_position_size:
        raise ValidationError(
            message=f"Volume {volume} exceeds max position size {settings.trading_max_position_size}",
            details={
                "volume": volume,
                "max_position_size": settings.trading_max_position_size,
            },
        )

    # Check margin sufficiency
    info = get_symbol_info(symbol)
    if not info:
        raise ValidationError(
            message=f"Cannot check margin: symbol {symbol} not found",
            details={"symbol": symbol},
        )

    price = info["ask"] if side == "buy" else info["bid"]
    order_type = mt5.ORDER_TYPE_BUY if side == "buy" else mt5.ORDER_TYPE_SELL

    margin = mt5.order_calc_margin(order_type, symbol, volume, price)

    if margin is None:
        logger.warning(
            "Could not calculate margin — proceeding without margin check",
            symbol=symbol,
            volume=volume,
        )
        return

    account_info = mt5.account_info()
    if account_info is None:
        logger.warning("Could not get account info — proceeding without margin check")
        return

    if margin > account_info.margin_free:
        raise ValidationError(
            message=f"Insufficient margin: required {margin:.2f} {account_info.currency}, "
                    f"free {account_info.margin_free:.2f} {account_info.currency}",
            details={
                "required_margin": margin,
                "free_margin": account_info.margin_free,
                "currency": account_info.currency,
            },
        )


def check_daily_loss(profit: float = 0.0) -> bool:
    """Check if daily loss limit is exceeded.

    Args:
        profit: Current session profit/loss.

    Returns:
        True if trading is allowed, False if daily loss limit hit.
    """
    settings = get_settings()

    if settings.trading_max_daily_loss <= 0:
        return True  # No limit

    account_info = mt5.account_info()
    if account_info is None:
        return True

    # Calculate current loss (negative profit)
    current_loss = abs(min(account_info.profit, 0))

    if current_loss >= settings.trading_max_daily_loss:
        logger.warning(
            "Daily loss limit reached",
            current_loss=current_loss,
            max_loss=settings.trading_max_daily_loss,
        )
        return False

    return True
