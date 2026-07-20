"""MT5 order placement and management — market and pending orders."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import MetaTrader5 as mt5

from mt5_exness.config import get_settings, ORDER_TYPE_MAP
from mt5_exness.exceptions import (
    TradingError,
    ValidationError,
    safe_mt5_operation,
    get_retcode_description,
)
from mt5_exness.logging import get_logger
from mt5_exness.market.symbols import get_symbol_info
from mt5_exness.trading.validation import validate_order, check_margin

logger = get_logger(__name__)

# MT5 order type constants
ORDER_TYPE_BUY = 0
ORDER_TYPE_SELL = 1
ORDER_TYPE_BUY_LIMIT = 2
ORDER_TYPE_SELL_LIMIT = 3
ORDER_TYPE_BUY_STOP = 4
ORDER_TYPE_SELL_STOP = 5

# MT5 trade action constants
TRADE_ACTION_DEAL = 1
TRADE_ACTION_PENDING = 5
TRADE_ACTION_SLTP = 6
TRADE_ACTION_MODIFY = 7
TRADE_ACTION_REMOVE = 8

# MT5 order type time constants
ORDER_TIME_GTC = 0  # Good till cancelled
ORDER_TIME_DAY = 1  # Good till day
ORDER_TIME_SPECIFIED = 2  # Good till specified date

# MT5 order filling constants
ORDER_FILLING_FOK = 0  # Fill or kill
ORDER_FILLING_IOC = 1  # Immediate or cancel
ORDER_FILLING_RETURN = 2  # Return execution

# Mapping of side to MT5 order type
SIDE_MAP: dict[str, int] = {
    "buy": ORDER_TYPE_BUY,
    "sell": ORDER_TYPE_SELL,
}


def _build_request(
    action: int,
    symbol: str,
    volume: float,
    order_type: int,
    price: float = 0.0,
    sl: float = 0.0,
    tp: float = 0.0,
    deviation: int | None = None,
    magic: int = 0,
    comment: str = "",
    expiration: datetime | None = None,
) -> dict[str, Any]:
    """Build an MT5 trade request dictionary.

    Args:
        action: Trade action (TRADE_ACTION_DEAL, TRADE_ACTION_PENDING, etc.)
        symbol: Symbol name.
        volume: Trade volume in lots.
        order_type: Order type (ORDER_TYPE_BUY, ORDER_TYPE_SELL, etc.)
        price: Order price.
        sl: Stop Loss price.
        tp: Take Profit price.
        deviation: Slippage in points.
        magic: Expert Advisor ID.
        comment: Order comment.
        expiration: Order expiration time (for pending orders).

    Returns:
        MT5 trade request dict.
    """
    settings = get_settings()

    request: dict[str, Any] = {
        "action": action,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "price": price,
        "sl": sl,
        "tp": tp,
        "deviation": deviation or settings.trading_default_slippage,
        "magic": magic,
        "comment": comment,
        "type_time": ORDER_TIME_GTC,
        "type_filling": ORDER_FILLING_IOC,
    }

    if expiration:
        request["type_time"] = ORDER_TIME_SPECIFIED
        request["expiration"] = expiration

    return request


def _process_result(result: Any, operation: str, details: dict[str, Any]) -> dict[str, Any]:
    """Process MT5 order send result and handle errors.

    Args:
        result: mt5.order_send() result.
        operation: Operation name for error messages.
        details: Additional context for error reporting.

    Returns:
        Result dict with ticket, volume, price, etc.

    Raises:
        TradingError: If the trade request was rejected.
    """
    if result is None:
        error = mt5.last_error()
        raise TradingError(
            message=f"{operation} failed: MT5 returned no result",
            details={**details, "mt5_error": str(error)},
        )

    retcode = result.retcode

    if retcode in (10008, 10009):  # Done / Completed
        logger.info(
            f"{operation} successful",
            ticket=result.order,
            volume=result.volume,
            price=result.price,
            retcode=retcode,
        )
        return {
            "success": True,
            "ticket": int(result.order),
            "volume": float(result.volume),
            "price": float(result.price),
            "comment": str(getattr(result, 'comment', '')),
            "retcode": int(retcode),
            "retcode_str": get_retcode_description(retcode),
        }

    # Handle specific error codes
    retcode_str = get_retcode_description(retcode)
    error_msg = f"{operation} rejected: {retcode_str}"

    if retcode == 10019:  # Not enough money
        raise TradingError(
            message=error_msg,
            details={**details, "retcode": retcode, "retcode_str": retcode_str},
        )
    elif retcode == 10014:  # Invalid volume
        raise ValidationError(
            message=error_msg,
            details={**details, "retcode": retcode, "retcode_str": retcode_str},
        )
    elif retcode == 10015:  # Invalid price
        raise ValidationError(
            message=error_msg,
            details={**details, "retcode": retcode, "retcode_str": retcode_str},
        )
    elif retcode == 10016:  # Invalid stops
        raise ValidationError(
            message=error_msg,
            details={**details, "retcode": retcode, "retcode_str": retcode_str},
        )
    elif retcode == 10013:  # Invalid request
        raise ValidationError(
            message=error_msg,
            details={**details, "retcode": retcode, "retcode_str": retcode_str},
        )
    else:
        raise TradingError(
            message=error_msg,
            details={**details, "retcode": retcode, "retcode_str": retcode_str},
        )


@safe_mt5_operation(error_type=TradingError)
def place_market_order(
    symbol: str,
    volume: float,
    side: str,
    sl: float = 0.0,
    tp: float = 0.0,
    deviation: int | None = None,
    magic: int = 0,
    comment: str = "",
) -> dict[str, Any]:
    """Place a market order (buy/sell) at current market price.

    Args:
        symbol: Symbol name (e.g., 'EURUSD').
        volume: Trade volume in lots.
        side: 'buy' or 'sell'.
        sl: Stop Loss price (0 = none).
        tp: Take Profit price (0 = none).
        deviation: Allowed slippage in points.
        magic: Expert Advisor identifier.
        comment: Order comment.

    Returns:
        Result dict with ticket, filled volume, price.

    Raises:
        ValidationError: If order parameters are invalid.
        TradingError: If order is rejected.
    """
    # Validate order
    validate_order(symbol, volume, side)
    check_margin(symbol, volume, side)

    # Get current price
    info = get_symbol_info(symbol)
    if not info:
        raise ValidationError(
            message=f"Symbol {symbol} not found",
            details={"symbol": symbol},
        )

    price = info["ask"] if side == "buy" else info["bid"]
    order_type = SIDE_MAP.get(side)

    if order_type is None:
        raise ValidationError(
            message=f"Invalid side: {side}. Must be 'buy' or 'sell'",
            details={"side": side},
        )

    request = _build_request(
        action=TRADE_ACTION_DEAL,
        symbol=symbol,
        volume=volume,
        order_type=order_type,
        price=price,
        sl=sl,
        tp=tp,
        deviation=deviation,
        magic=magic,
        comment=comment,
    )

    logger.info(
        "Placing market order",
        symbol=symbol,
        side=side,
        volume=volume,
        price=price,
    )

    result = mt5.order_send(request)
    return _process_result(result, f"Market {side}", {
        "symbol": symbol,
        "volume": volume,
        "side": side,
        "price": price,
    })


@safe_mt5_operation(error_type=TradingError)
def place_pending_order(
    symbol: str,
    volume: float,
    side: str,
    order_type: str,
    price: float,
    sl: float = 0.0,
    tp: float = 0.0,
    deviation: int | None = None,
    magic: int = 0,
    comment: str = "",
    expiration: datetime | None = None,
) -> dict[str, Any]:
    """Place a pending order (limit/stop).

    Args:
        symbol: Symbol name.
        volume: Volume in lots.
        side: 'buy' or 'sell'.
        order_type: Pending order type: 'buy_limit', 'sell_limit', 'buy_stop', 'sell_stop'.
        price: Order price.
        sl: Stop Loss price.
        tp: Take Profit price.
        deviation: Allowed slippage.
        magic: EA identifier.
        comment: Order comment.
        expiration: Order expiration datetime.

    Returns:
        Result dict with ticket.

    Raises:
        ValidationError: If parameters invalid.
        TradingError: If order rejected.
    """
    # Map order type string to MT5 constant
    mt5_order_type = ORDER_TYPE_MAP.get(order_type)
    if mt5_order_type is None:
        raise ValidationError(
            message=f"Invalid pending order type: {order_type}",
            details={
                "order_type": order_type,
                "valid_types": list(ORDER_TYPE_MAP.keys()),
            },
        )

    validate_order(symbol, volume, side)
    check_margin(symbol, volume, side)

    request = _build_request(
        action=TRADE_ACTION_PENDING,
        symbol=symbol,
        volume=volume,
        order_type=mt5_order_type,
        price=price,
        sl=sl,
        tp=tp,
        deviation=deviation,
        magic=magic,
        comment=comment,
        expiration=expiration,
    )

    logger.info(
        "Placing pending order",
        symbol=symbol,
        order_type=order_type,
        volume=volume,
        price=price,
    )

    result = mt5.order_send(request)
    return _process_result(result, f"Pending {order_type}", {
        "symbol": symbol,
        "volume": volume,
        "order_type": order_type,
        "price": price,
    })


@safe_mt5_operation(error_type=TradingError)
def modify_position(
    ticket: int,
    sl: float = 0.0,
    tp: float = 0.0,
) -> dict[str, Any]:
    """Modify Stop Loss and/or Take Profit on an open position.

    Args:
        ticket: Position ticket number.
        sl: New Stop Loss price (0 = no change).
        tp: New Take Profit price (0 = no change).

    Returns:
        Result dict.

    Raises:
        TradingError: If modification fails.
    """
    # Get current position
    positions = mt5.positions_get(ticket=ticket)
    if positions is None or len(positions) == 0:
        raise TradingError(
            message=f"Position {ticket} not found",
            details={"ticket": ticket},
        )

    position = positions[0]

    # Use current values if not specified
    sl = sl if sl != 0.0 else position.sl
    tp = tp if tp != 0.0 else position.tp

    request = {
        "action": TRADE_ACTION_SLTP,
        "symbol": position.symbol,
        "position": ticket,
        "sl": sl,
        "tp": tp,
        "magic": position.magic,
        "comment": "Modify SL/TP",
    }

    logger.info(
        "Modifying position",
        ticket=ticket,
        sl=sl,
        tp=tp,
    )

    result = mt5.order_send(request)
    return _process_result(result, "Modify position", {
        "ticket": ticket,
        "sl": sl,
        "tp": tp,
    })


@safe_mt5_operation(error_type=TradingError)
def modify_order(
    ticket: int,
    price: float = 0.0,
    sl: float = 0.0,
    tp: float = 0.0,
    expiration: datetime | None = None,
) -> dict[str, Any]:
    """Modify a pending order.

    Args:
        ticket: Order ticket number.
        price: New order price (0 = no change).
        sl: New Stop Loss (0 = no change).
        tp: New Take Profit (0 = no change).
        expiration: New expiration date.

    Returns:
        Result dict.

    Raises:
        TradingError: If modification fails.
    """
    orders = mt5.orders_get(ticket=ticket)
    if orders is None or len(orders) == 0:
        raise TradingError(
            message=f"Pending order {ticket} not found",
            details={"ticket": ticket},
        )

    order = orders[0]

    price = price if price != 0.0 else order.price_open
    sl = sl if sl != 0.0 else order.sl
    tp = tp if tp != 0.0 else order.tp

    request = {
        "action": TRADE_ACTION_MODIFY,
        "symbol": order.symbol,
        "order": ticket,
        "price": price,
        "sl": sl,
        "tp": tp,
        "magic": order.magic,
        "comment": "Modify order",
    }

    if expiration:
        request["type_time"] = ORDER_TIME_SPECIFIED
        request["expiration"] = expiration
    else:
        request["type_time"] = ORDER_TIME_GTC

    logger.info(
        "Modifying pending order",
        ticket=ticket,
        price=price,
        sl=sl,
        tp=tp,
    )

    result = mt5.order_send(request)
    return _process_result(result, "Modify order", {
        "ticket": ticket,
        "price": price,
        "sl": sl,
        "tp": tp,
    })


@safe_mt5_operation(error_type=TradingError)
def cancel_order(ticket: int) -> dict[str, Any]:
    """Cancel/remove a pending order.

    Args:
        ticket: Order ticket number.

    Returns:
        Result dict.
    """
    orders = mt5.orders_get(ticket=ticket)
    if orders is None or len(orders) == 0:
        raise TradingError(
            message=f"Pending order {ticket} not found",
            details={"ticket": ticket},
        )

    order = orders[0]

    request = {
        "action": TRADE_ACTION_REMOVE,
        "symbol": order.symbol,
        "order": ticket,
        "magic": order.magic,
        "comment": "Cancel order",
    }

    logger.info("Cancelling pending order", ticket=ticket)

    result = mt5.order_send(request)
    return _process_result(result, "Cancel order", {"ticket": ticket})
