"""Click CLI commands for market data queries.

Provides the ``market`` command group with subcommands for querying
symbol information, candlestick/rate data, and tick data from the
MT5 terminal.

Usage examples::

    mt5 market symbols
    mt5 market symbols --watchlist
    mt5 market symbol EURUSD
    mt5 market rates EURUSD --timeframe H1 --count 20
    mt5 market tick EURUSD
"""

from __future__ import annotations


import click

from mt5_exness.config.schema import Timeframe
from mt5_exness.exceptions import MarketDataError
from mt5_exness.logging import get_logger
from mt5_exness.market.rates import get_rates
from mt5_exness.market.symbols import get_symbol_info, get_symbols, get_watchlist_symbols
from mt5_exness.market.ticks import get_tick

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Timeframe lookup
# ---------------------------------------------------------------------------
_TIMEFRAMES: dict[str, Timeframe] = {
    "M1": Timeframe.M1,
    "M5": Timeframe.M5,
    "M15": Timeframe.M15,
    "M30": Timeframe.M30,
    "H1": Timeframe.H1,
    "H4": Timeframe.H4,
    "D1": Timeframe.D1,
    "W1": Timeframe.W1,
    "MN1": Timeframe.MN1,
}

# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------


def _format_table(header: list[str], rows: list[list[str]]) -> str:
    """Build a human-readable aligned text table.

    Args:
        header: Column header labels.
        rows: List of row values (stringified).

    Returns:
        Formatted table string.
    """
    col_widths = [len(h) for h in header]
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(cell))

    sep = "  ".join("=" * w for w in col_widths)
    hdr = "  ".join(h.ljust(w) for h, w in zip(header, col_widths))

    lines: list[str] = [sep, hdr, sep]
    for row in rows:
        lines.append("  ".join(c.ljust(w) for c, w in zip(row, col_widths)))
    lines.append(sep)

    return "\n".join(lines)


def _format_labeled(items: list[tuple[str, object]]) -> str:
    """Build an aligned ``label : value`` listing.

    Args:
        items: Pairs of label and value to display.

    Returns:
        Formatted string with left-aligned labels.
    """
    if not items:
        return ""
    label_width = max(len(str(label)) for label, _ in items)
    return "\n".join(
        f"  {str(label).ljust(label_width)} : {value}" for label, value in items
    )


# ---------------------------------------------------------------------------
# Command group
# ---------------------------------------------------------------------------


@click.group(name="market")
def market_group() -> None:
    """Market data commands: symbols, rates, ticks."""


# ---------------------------------------------------------------------------
# mt5 market symbols
# ---------------------------------------------------------------------------


@market_group.command(name="symbols")
@click.option(
    "--watchlist",
    "-w",
    is_flag=True,
    default=False,
    help="Only show symbols in the configured watchlist",
)
def symbols_command(watchlist: bool) -> None:
    """List available trading symbols with current prices."""
    try:
        if watchlist:
            data = get_watchlist_symbols()
            logger.info("Fetched watchlist symbols", count=len(data))
        else:
            data = get_symbols()
            logger.info("Fetched all symbols", count=len(data))
    except MarketDataError as exc:
        click.echo(f"Error: {exc.message}", err=True)
        raise SystemExit(1) from exc

    if not data:
        click.echo("No symbols found.")
        return

    header = ["name", "bid", "ask", "spread", "digits", "volume_min", "volume_max"]
    rows: list[list[str]] = []
    for s in data:
        rows.append(
            [
                str(s.get("name", "")),
                str(s.get("bid", "")),
                str(s.get("ask", "")),
                str(s.get("spread", "")),
                str(s.get("digits", "")),
                str(s.get("min_volume", "")),
                str(s.get("max_volume", "")),
            ]
        )

    click.echo(_format_table(header, rows))
    click.echo(f"\nTotal symbols: {len(data)}")


# ---------------------------------------------------------------------------
# mt5 market symbol <name>
# ---------------------------------------------------------------------------


@market_group.command(name="symbol")
@click.argument("name")
def symbol_command(name: str) -> None:
    """Show detailed information for a single symbol."""
    try:
        info = get_symbol_info(name)
    except MarketDataError as exc:
        click.echo(f"Error: {exc.message}", err=True)
        raise SystemExit(1) from exc

    if info is None:
        click.echo(
            f"Symbol '{name}' not found.\n"
            f"Use 'mt5 market symbols' to list available symbols.",
            err=True,
        )
        raise SystemExit(1)

    click.echo(_format_labeled(sorted(info.items())))


# ---------------------------------------------------------------------------
# mt5 market rates <symbol>
# ---------------------------------------------------------------------------


@market_group.command(name="rates")
@click.argument("symbol")
@click.option(
    "--timeframe",
    "-t",
    type=click.Choice(list(_TIMEFRAMES.keys()), case_sensitive=False),
    default="H1",
    show_default=True,
    help="Candlestick timeframe",
)
@click.option(
    "--count",
    "-c",
    type=click.IntRange(1, 100),
    default=10,
    show_default=True,
    help="Number of candles to fetch (max 100)",
)
def rates_command(symbol: str, timeframe: str, count: int) -> None:
    """Show candlestick/rate data for a symbol sorted by time (ascending)."""
    tf_key = timeframe.upper()
    if tf_key not in _TIMEFRAMES:
        valid = ", ".join(_TIMEFRAMES)
        click.echo(
            f"Invalid timeframe: '{timeframe}'.\nValid options: {valid}",
            err=True,
        )
        raise SystemExit(1)

    try:
        candles = get_rates(symbol, timeframe=_TIMEFRAMES[tf_key], count=count)
    except MarketDataError as exc:
        click.echo(f"Error: {exc.message}", err=True)
        raise SystemExit(1) from exc

    if not candles:
        click.echo(f"No rate data available for {symbol}.")
        return

    # Ensure ascending chronological order
    candles.sort(key=lambda c: c.get("time", ""))

    header = ["time", "open", "high", "low", "close", "tick_volume", "spread"]
    rows: list[list[str]] = []
    for c in candles:
        rows.append(
            [
                str(c.get("time", "")),
                str(c.get("open", "")),
                str(c.get("high", "")),
                str(c.get("low", "")),
                str(c.get("close", "")),
                str(c.get("tick_volume", "")),
                str(c.get("spread", "")),
            ]
        )

    click.echo(_format_table(header, rows))


# ---------------------------------------------------------------------------
# mt5 market tick <symbol>
# ---------------------------------------------------------------------------


@market_group.command(name="tick")
@click.argument("symbol")
def tick_command(symbol: str) -> None:
    """Show the latest tick for a symbol."""
    try:
        tick_data = get_tick(symbol)
    except MarketDataError as exc:
        click.echo(f"Error: {exc.message}", err=True)
        raise SystemExit(1) from exc

    if tick_data is None:
        click.echo(f"No tick data available for {symbol}.")
        return

    items: list[tuple[str, object]] = [
        ("time", tick_data.get("time", "")),
        ("bid", tick_data.get("bid", "")),
        ("ask", tick_data.get("ask", "")),
        ("last", tick_data.get("last", "")),
        ("volume", tick_data.get("volume", "")),
        ("flags", tick_data.get("flags", "")),
    ]
    click.echo(_format_labeled(items))
