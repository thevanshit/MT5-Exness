"""MT5 position closure and management."""

from __future__ import annotations

from typing import Any

import MetaTrader5 as mt5

from mt5_exness.config import get_settings
from mt5_exness.exceptions import TradingError, ValidationError, safe_mt5_operation
from mt5_exness.logging import get_logger
from mt5_exness.trading.orders import (
    TRADE_ACTION_DEAL,
    ORDER_TYPE_BUY,
    ORDER_TYPE_SELL,
    _process_result,
)

logger = get_logger(__name__)


@safe_mt5_operation(error_type=TradingError)
def close_position(
    ticket: int,
    deviation: int | None = None,
    comment: str = "Close position",
) -> dict[str, Any]:
    """Close an open position by ticket number.

    Args:
        ticket: Position ticket number.
        deviation: Allowed slippage in points.
        comment: Close comment.

    Returns:
        Result dict.

    Raises:
        TradingError: If position not found or close fails.
    """
    positions = mt5.positions_get(ticket=ticket)
    if positions is None or len(positions) == 0:
        raise TradingError(
            message=f"Position {ticket} not found",
            details={"ticket": ticket},
        )

    position = positions[0]
    symbol_info = mt5.symbol_info(position.symbol)
    if not symbol_info:
        raise TradingError(
            message=f"Symbol {position.symbol} not available",
            details={"ticket": ticket, "symbol": position.symbol},
        )

    # Determine close order type (opposite of position)
    pos_type = position.type
    close_type = ORDER_TYPE_SELL if pos_type == ORDER_TYPE_BUY else ORDER_TYPE_BUY
    close_price = symbol_info.bid if pos_type == ORDER_TYPE_BUY else symbol_info.ask

    settings = get_settings()

    request = {
        "action": TRADE_ACTION_DEAL,
        "symbol": position.symbol,
        "volume": position.volume,
        "type": close_type,
        "position": ticket,
        "price": close_price,
        "deviation": deviation or settings.trading_default_slippage,
        "magic": position.magic,
        "comment": comment,
        "type_filling": mt5.ORDER_FILLING_IOC,
        "type_time": mt5.ORDER_TIME_GTC,
    }

    side = "sell" if pos_type == ORDER_TYPE_BUY else "buy"
    logger.info(
        "Closing position",
        ticket=ticket,
        symbol=position.symbol,
        volume=position.volume,
        side=side,
        price=close_price,
    )

    result = mt5.order_send(request)
    return _process_result(result, f"Close position {ticket}", {
        "ticket": ticket,
        "symbol": position.symbol,
        "volume": position.volume,
    })


@safe_mt5_operation(error_type=TradingError, default_return=[])
def close_positions_by_symbol(symbol: str) -> list[dict[str, Any]]:
    """Close all open positions for a given symbol.

    Args:
        symbol: Symbol name.

    Returns:
        List of close result dicts for each position closed.
    """
    positions = mt5.positions_get(symbol=symbol)
    if positions is None:
        return []

    results = []
    for position in positions:
        try:
            result = close_position(position.ticket)
            results.append(result)
        except TradingError as e:
            logger.error(
                "Failed to close position",
                ticket=position.ticket,
                error=str(e),
            )
            results.append({
                "success": False,
                "ticket": int(position.ticket),
                "error": str(e),
            })

    return results


@safe_mt5_operation(error_type=TradingError, default_return=[])
def close_all_positions() -> list[dict[str, Any]]:
    """Close all open positions across all symbols.

    Returns:
        List of close result dicts.
    """
    positions = mt5.positions_get()
    if positions is None:
        return []

    results = []
    for position in positions:
        try:
            result = close_position(position.ticket)
            results.append(result)
        except TradingError as e:
            logger.error(
                "Failed to close position",
                ticket=position.ticket,
                error=str(e),
            )
            results.append({
                "success": False,
                "ticket": int(position.ticket),
                "error": str(e),
            })

    return results


@safe_mt5_operation(error_type=TradingError)
def close_position_partial(
    ticket: int,
    volume: float,
    deviation: int | None = None,
) -> dict[str, Any]:
    """Partially close an open position.

    Args:
        ticket: Position ticket number.
        volume: Volume to close in lots.
        deviation: Allowed slippage.

    Returns:
        Result dict.
    """
    positions = mt5.positions_get(ticket=ticket)
    if positions is None or len(positions) == 0:
        raise TradingError(
            message=f"Position {ticket} not found",
            details={"ticket": ticket},
        )

    position = positions[0]

    if volume > position.volume:
        raise ValidationError(
            message=f"Cannot close {volume} lots — position only has {position.volume}",
            details={
                "ticket": ticket,
                "requested_volume": volume,
                "available_volume": position.volume,
            },
        )

    symbol_info = mt5.symbol_info(position.symbol)
    if not symbol_info:
        raise TradingError(
            message=f"Symbol {position.symbol} not available",
            details={"ticket": ticket},
        )

    pos_type = position.type
    close_type = ORDER_TYPE_SELL if pos_type == ORDER_TYPE_BUY else ORDER_TYPE_BUY
    close_price = symbol_info.bid if pos_type == ORDER_TYPE_BUY else symbol_info.ask

    request = {
        "action": TRADE_ACTION_DEAL,
        "symbol": position.symbol,
        "volume": volume,
        "type": close_type,
        "position": ticket,
        "price": close_price,
        "deviation": deviation or get_settings().trading_default_slippage,
        "magic": position.magic,
        "comment": f"Partial close {volume}",
        "type_filling": mt5.ORDER_FILLING_IOC,
        "type_time": mt5.ORDER_TIME_GTC,
    }

    logger.info(
        "Partially closing position",
        ticket=ticket,
        volume=volume,
        remaining=position.volume - volume,
    )

    result = mt5.order_send(request)
    return _process_result(result, f"Partial close {ticket}", {
        "ticket": ticket,
        "volume": volume,
    })
