"""Click-based CLI commands for account management.

Provides subcommands to display account information, open positions,
pending orders, trade history, and risk metrics.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import click

from mt5_exness.account.history import get_history
from mt5_exness.account.info import get_account_info
from mt5_exness.account.orders import get_orders
from mt5_exness.account.positions import get_positions
from mt5_exness.exceptions import ConnectionError, MarketDataError
from mt5_exness.logging import get_logger
from mt5_exness.trading.risk import get_account_risk_metrics

logger = get_logger(__name__)


# ── Formatting Helpers ───────────────────────────────────────────────


def _colorize_profit(profit: float) -> str:
    """Colour a profit value: green for positive, red for negative.

    Args:
        profit: The profit value to colour.

    Returns:
        Click-styled string with the appropriate colour.
    """
    if profit > 0:
        return click.style(f"{profit:+.2f}", fg="green")
    if profit < 0:
        return click.style(f"{profit:.2f}", fg="red")
    return click.style(f"{profit:.2f}", fg="white")


def _format_amount(value: float, currency: str = "") -> str:
    """Format a monetary amount with an optional currency prefix.

    Positive amounts are coloured green, negative amounts red.

    Args:
        value: The numeric amount.
        currency: Optional currency code (e.g. ``"USD"``).

    Returns:
        Formatted and coloured string.
    """
    prefix = f"{currency} " if currency else ""
    if value > 0:
        return click.style(f"{prefix}{value:+.2f}", fg="green")
    if value < 0:
        return click.style(f"{prefix}{value:.2f}", fg="red")
    return click.style(f"{prefix}{value:.2f}", fg="white")


def _format_price(value: float | None, decimals: int = 5) -> str:
    """Format a price value, showing an em dash for zero/unset.

    Args:
        value: Price or stop level.
        decimals: Number of decimal places (default 5).

    Returns:
        Formatted price string or an em dash.
    """
    if not value:
        return "—"
    return f"{value:.{decimals}f}"


def _format_time(iso_time: str) -> str:
    """Format an ISO timestamp to a short display string.

    Strips the date portion from full ISO timestamps for compact display.

    Args:
        iso_time: ISO 8601 datetime string.

    Returns:
        Short time string or the original if already short.
    """
    if not iso_time or iso_time.startswith("1970"):
        return "—"
    if len(iso_time) > 19:
        return iso_time[:19].replace("T", " ")
    return iso_time.replace("T", " ") if "T" in iso_time else iso_time


def _print_table(headers: list[str], rows: list[list[Any]]) -> None:
    """Print an aligned table with column headers and data rows.

    Args:
        headers: Column header strings.
        rows: Data rows, each a list of column values.
    """
    str_rows = [[str(cell) for cell in row] for row in rows]

    widths = [len(h) for h in headers]
    for row in str_rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    click.echo("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    click.echo("  ".join("-" * w for w in widths))
    for row in str_rows:
        click.echo("  ".join(c.ljust(w) for c, w in zip(row, widths)))


# ── Error Handling ───────────────────────────────────────────────────


def _handle_error(error: Exception) -> None:
    """Log an MT5 error and display a user-friendly message, then exit.

    Args:
        error: The exception (typically :class:`ConnectionError` or
            :class:`MarketDataError`).
    """
    code = getattr(error, "code", "UNKNOWN")
    message = getattr(error, "message", str(error))
    logger.error("CLI command failed", code=code, message=message)
    click.echo(click.style(f"Error [{code}]: {message}", fg="red"), err=True)
    details = getattr(error, "details", None)
    if details:
        click.echo(click.style(f"  Details: {details}", fg="yellow"), err=True)
    click.get_current_context().exit(1)


# ── Account Group ────────────────────────────────────────────────────


@click.group(name="account")
def account_group() -> None:
    """MT5 account management commands."""
    pass


# ── Info ─────────────────────────────────────────────────────────────


@account_group.command(name="info")
def info_command() -> None:
    """Display account information (balance, equity, margin, leverage, etc.)."""
    try:
        info = get_account_info()
    except (ConnectionError, MarketDataError) as e:
        _handle_error(e)
        return

    currency = info.get("currency", "")
    click.echo()
    click.echo(click.style("Account Information", bold=True))
    _print_table(
        ["Field", "Value"],
        [
            ["Login", str(info.get("login", ""))],
            ["Name", str(info.get("name", ""))],
            ["Server", str(info.get("server", ""))],
            ["Currency", currency],
            ["Company", str(info.get("company", ""))],
            ["Balance", _format_amount(info.get("balance", 0.0), currency)],
            ["Equity", _format_amount(info.get("equity", 0.0), currency)],
            ["Margin", f'{info.get("margin", 0.0):.2f}'],
            ["Free Margin", f'{info.get("margin_free", 0.0):.2f}'],
            ["Margin Level", f'{info.get("margin_level", 0.0):.2f}%'],
            ["Leverage", f'1:{info.get("leverage", 0)}'],
            ["Profit", _colorize_profit(info.get("profit", 0.0))],
        ],
    )


# ── Positions ────────────────────────────────────────────────────────


@account_group.command(name="positions")
@click.option(
    "--symbol",
    "-s",
    default=None,
    help="Filter positions by symbol (e.g. EURUSD).",
)
def positions_command(symbol: str | None) -> None:
    """List open positions, optionally filtered by symbol."""
    try:
        positions = get_positions(symbol=symbol)
    except (ConnectionError, MarketDataError) as e:
        _handle_error(e)
        return

    if not positions:
        click.echo("No open positions")
        return

    click.echo()
    click.echo(click.style("Open Positions", bold=True))
    rows: list[list[Any]] = []
    for p in positions:
        rows.append(
            [
                str(p.get("ticket", "")),
                str(p.get("symbol", "")),
                str(p.get("type_str", "")),
                f'{p.get("volume", 0.0):.2f}',
                f'{p.get("price_open", 0.0):.5f}',
                f'{p.get("price_current", 0.0):.5f}',
                _format_price(p.get("sl")),
                _format_price(p.get("tp")),
                _colorize_profit(p.get("profit", 0.0)),
            ]
        )
    _print_table(
        ["Ticket", "Symbol", "Type", "Volume", "Price Open", "Price Curr", "SL", "TP", "Profit"],
        rows,
    )


# ── Orders ───────────────────────────────────────────────────────────


@account_group.command(name="orders")
@click.option(
    "--symbol",
    "-s",
    default=None,
    help="Filter orders by symbol (e.g. EURUSD).",
)
def orders_command(symbol: str | None) -> None:
    """List pending orders, optionally filtered by symbol."""
    try:
        orders = get_orders(symbol=symbol)
    except (ConnectionError, MarketDataError) as e:
        _handle_error(e)
        return

    if not orders:
        click.echo("No pending orders")
        return

    click.echo()
    click.echo(click.style("Pending Orders", bold=True))
    rows: list[list[Any]] = [
        [
            str(o.get("ticket", "")),
            str(o.get("symbol", "")),
            str(o.get("type_str", "")),
            f'{o.get("volume_initial", 0.0):.2f}',
            f'{o.get("volume_current", 0.0):.2f}',
            f'{o.get("price_open", 0.0):.5f}',
            _format_price(o.get("sl")),
            _format_price(o.get("tp")),
            str(o.get("state_str", "")),
        ]
        for o in orders
    ]
    _print_table(
        ["Ticket", "Symbol", "Type", "Vol Init", "Vol Curr", "Price Open", "SL", "TP", "State"],
        rows,
    )


# ── History ──────────────────────────────────────────────────────────


@account_group.command(name="history")
@click.option(
    "--days",
    "-d",
    default=7,
    type=int,
    show_default=True,
    help="Number of days of history to retrieve.",
)
def history_command(days: int) -> None:
    """Show recent deal history for the specified number of days."""
    date_from = datetime.now() - timedelta(days=days)

    try:
        deals = get_history(date_from=date_from)
    except (ConnectionError, MarketDataError) as e:
        _handle_error(e)
        return

    if not deals:
        click.echo("No history found")
        return

    click.echo()
    click.echo(click.style(f"Deal History (last {days} day{'s' if days != 1 else ''})", bold=True))
    rows: list[list[Any]] = []
    for d in deals:
        rows.append(
            [
                str(d.get("ticket", "")),
                str(d.get("symbol", "")),
                str(d.get("type_str", "")),
                f'{d.get("volume", 0.0):.2f}',
                f'{d.get("price", 0.0):.5f}',
                _colorize_profit(d.get("profit", 0.0)),
                _format_time(d.get("time", "")),
            ]
        )
    _print_table(
        ["Ticket", "Symbol", "Type", "Volume", "Price", "Profit", "Time"],
        rows,
    )


# ── Risk ─────────────────────────────────────────────────────────────


@account_group.command(name="risk")
def risk_command() -> None:
    """Display account risk metrics (margin level, exposure, etc.)."""
    try:
        metrics = get_account_risk_metrics()
    except (ConnectionError, MarketDataError) as e:
        _handle_error(e)
        return

    if not metrics:
        click.echo("Unable to retrieve risk metrics — account may not be connected")
        return

    currency = metrics.get("currency", "")
    click.echo()
    click.echo(click.style("Risk Metrics", bold=True))
    _print_table(
        ["Metric", "Value"],
        [
            ["Balance", _format_amount(metrics.get("balance", 0.0), currency)],
            ["Equity", _format_amount(metrics.get("equity", 0.0), currency)],
            ["Margin", f'{metrics.get("margin", 0.0):.2f}'],
            ["Free Margin", f'{metrics.get("free_margin", 0.0):.2f}'],
            ["Margin Level", f'{metrics.get("margin_level", 0.0):.2f}%'],
            ["Open Positions", str(metrics.get("open_positions", 0))],
            ["Total Volume", f'{metrics.get("total_volume", 0.0):.2f}'],
            ["Total Profit", _colorize_profit(metrics.get("total_profit", 0.0))],
            ["Leverage", f'1:{metrics.get("leverage", 0)}'],
            ["Currency", currency],
        ],
    )
