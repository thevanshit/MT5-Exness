"""Click-based CLI commands for trading operations — market/pending orders,
position management, and risk calculations."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import click

from mt5_exness.exceptions import TradingError, ValidationError, get_retcode_description
from mt5_exness.logging import get_logger
from mt5_exness.trading.orders import (
    modify_position,
    place_market_order,
    place_pending_order,
)
from mt5_exness.trading.positions import (
    close_all_positions,
    close_position,
    close_positions_by_symbol,
)
from mt5_exness.trading.risk import calculate_position_size

logger = get_logger(__name__)


# ── Helpers ─────────────────────────────────────────────────────────────


def _show_result(result: dict[str, Any], title: str = "Result") -> None:
    """Display a successful trade result to the user.

    Prints key fields from the MT5 order result dictionary in a
    human-readable format.
    """
    ticket = result.get("ticket", "—")
    volume = result.get("volume", "—")
    price = result.get("price", "—")
    retcode = result.get("retcode")
    retcode_str = result.get("retcode_str", "")

    parts = [f"{title}: ticket={ticket}, volume={volume}, price={price}"]
    if retcode is not None:
        parts.append(f"retcode={retcode} ({retcode_str})")

    click.echo(" | ".join(parts))
    logger.info(
        "CLI trade command succeeded",
        title=title,
        ticket=ticket,
        volume=volume,
        price=price,
    )


def _handle_command_error(error: Exception) -> None:
    """Display a user-friendly error message for trading exceptions.

    Routes ``ValidationError`` and ``TradingError`` to distinct
    output styles and re-raises all other exceptions.
    """
    if isinstance(error, ValidationError):
        details = error.details or {}
        parts = [f"Validation error: {error.message}"]
        if details:
            parts.append(f"details={details}")
        click.echo(click.style(" | ".join(parts), fg="yellow"))
        logger.warning("CLI validation error", error=str(error), details=details)

    elif isinstance(error, TradingError):
        details = error.details or {}
        retcode = details.get("retcode")
        retcode_str = details.get("retcode_str")
        if retcode is not None and retcode_str is None:
            retcode_str = get_retcode_description(retcode)

        parts = [f"Trade error: {error.message}"]
        if retcode_str:
            parts.append(f"retcode={retcode} ({retcode_str})")
        if details:
            parts.append(f"details={details}")
        click.echo(click.style(" | ".join(parts), fg="red"))
        logger.error("CLI trade error", error=str(error), details=details)

    else:
        raise


# ── Trade Group ─────────────────────────────────────────────────────────


@click.group(name="trade")
def trade_group() -> None:
    """Execute trading operations — market/pending orders, positions, risk."""
    pass


# ── Market Order ────────────────────────────────────────────────────────


@trade_group.command()
@click.argument("symbol", type=str)
@click.argument("side", type=click.Choice(["buy", "sell"]))
@click.argument("volume", type=float)
@click.option("--sl", type=float, default=None, help="Stop loss price")
@click.option("--tp", type=float, default=None, help="Take profit price")
@click.option("--deviation", type=int, default=None, help="Slippage in points")
@click.option("--magic", type=int, default=0, show_default=True, help="EA identifier")
@click.option("--comment", type=str, default="", help="Order comment")
def market(
    symbol: str,
    side: str,
    volume: float,
    sl: float | None,
    tp: float | None,
    deviation: int | None,
    magic: int,
    comment: str,
) -> None:
    """Place a market order (buy/sell) at current price.

    SYMBOL is the instrument to trade (e.g. EURUSD).

    SIDE is \"buy\" or \"sell\".

    VOLUME is the trade size in lots.
    """
    try:
        result = place_market_order(
            symbol=symbol,
            volume=volume,
            side=side,
            sl=sl if sl is not None else 0.0,
            tp=tp if tp is not None else 0.0,
            deviation=deviation,
            magic=magic,
            comment=comment,
        )
        _show_result(result, title=f"Market {side}")
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)


# ── Pending Order ───────────────────────────────────────────────────────


@trade_group.command()
@click.argument("symbol", type=str)
@click.argument("side", type=click.Choice(["buy", "sell"]))
@click.argument(
    "order_type",
    type=click.Choice(["buy_limit", "sell_limit", "buy_stop", "sell_stop"]),
)
@click.argument("price", type=float)
@click.argument("volume", type=float)
@click.option("--sl", type=float, default=None, help="Stop loss price")
@click.option("--tp", type=float, default=None, help="Take profit price")
@click.option("--deviation", type=int, default=None, help="Slippage in points")
@click.option("--magic", type=int, default=0, show_default=True, help="EA identifier")
@click.option("--comment", type=str, default="", help="Order comment")
@click.option(
    "--expiration",
    type=str,
    default=None,
    help="ISO datetime for order expiry (e.g. 2026-07-21T15:00:00)",
)
def pending(
    symbol: str,
    side: str,
    order_type: str,
    price: float,
    volume: float,
    sl: float | None,
    tp: float | None,
    deviation: int | None,
    magic: int,
    comment: str,
    expiration: str | None,
) -> None:
    """Place a pending order (limit/stop).

    SYMBOL is the instrument to trade (e.g. EURUSD).

    SIDE is \"buy\" or \"sell\".

    ORDER_TYPE is one of: buy_limit, sell_limit, buy_stop, sell_stop.

    PRICE is the order trigger price.

    VOLUME is the trade size in lots.
    """
    try:
        parsed_expiration: datetime | None = None
        if expiration:
            parsed_expiration = datetime.fromisoformat(expiration)

        result = place_pending_order(
            symbol=symbol,
            volume=volume,
            side=side,
            order_type=order_type,
            price=price,
            sl=sl if sl is not None else 0.0,
            tp=tp if tp is not None else 0.0,
            deviation=deviation,
            magic=magic,
            comment=comment,
            expiration=parsed_expiration,
        )
        _show_result(result, title=f"Pending {order_type}")
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)


# ── Close Position ──────────────────────────────────────────────────────


@trade_group.command()
@click.argument("ticket", type=int)
def close(ticket: int) -> None:
    """Close an open position by ticket number."""
    try:
        result = close_position(ticket=ticket)
        _show_result(result, title=f"Close #{ticket}")
        click.echo(f"Position {ticket} closed successfully.")
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)


# ── Close Positions by Symbol ───────────────────────────────────────────


@trade_group.command(name="close-symbol")
@click.argument("symbol", type=str)
def close_symbol(symbol: str) -> None:
    """Close all open positions for a given symbol."""
    try:
        results = close_positions_by_symbol(symbol=symbol)
        count = len(results)
        successes = sum(1 for r in results if r.get("success"))
        click.echo(
            f"Closed {successes}/{count} position(s) for {symbol}."
        )
        logger.info(
            "Closed positions by symbol",
            symbol=symbol,
            total=count,
            successful=successes,
        )
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)


# ── Close All Positions ─────────────────────────────────────────────────


@trade_group.command(name="close-all")
def close_all() -> None:
    """Close all open positions across all symbols."""
    try:
        results = close_all_positions()
        count = len(results)
        successes = sum(1 for r in results if r.get("success"))
        click.echo(f"Closed {successes}/{count} position(s) across all symbols.")
        logger.info(
            "Closed all positions",
            total=count,
            successful=successes,
        )
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)


# ── Modify Position ─────────────────────────────────────────────────────


@trade_group.command()
@click.argument("ticket", type=int)
@click.option("--sl", type=float, default=None, help="New stop loss price")
@click.option("--tp", type=float, default=None, help="New take profit price")
def modify(
    ticket: int,
    sl: float | None,
    tp: float | None,
) -> None:
    """Modify stop loss and/or take profit on an open position."""
    try:
        result = modify_position(
            ticket=ticket,
            sl=sl if sl is not None else 0.0,
            tp=tp if tp is not None else 0.0,
        )
        _show_result(result, title=f"Modify #{ticket}")
        click.echo(f"Position {ticket} SL/TP updated.")
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)


# ── Position Size ───────────────────────────────────────────────────────


@trade_group.command()
@click.argument("symbol", type=str)
@click.option("--risk", type=float, default=None, help="Risk percentage of balance")
@click.option(
    "--sl-points",
    type=int,
    default=None,
    help="Stop loss in points for risk calculation",
)
def size(symbol: str, risk: float | None, sl_points: int | None) -> None:
    """Calculate the recommended position size in lots based on risk."""
    try:
        position_size = calculate_position_size(
            symbol=symbol,
            risk_percent=risk,
            stop_loss_points=sl_points,
        )
        click.echo(
            f"Calculated position size for {symbol}: "
            f"{position_size:.2f} lots"
        )
        logger.info(
            "Calculated position size via CLI",
            symbol=symbol,
            risk_percent=risk,
            sl_points=sl_points,
            position_size=position_size,
        )
    except (ValidationError, TradingError) as exc:
        _handle_command_error(exc)
