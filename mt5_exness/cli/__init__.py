"""Command-line interface for the MT5-Exness trading system.

Provides Click-based CLI with subcommands for health monitoring,
account management, trading operations, market data, and system tasks.
"""

from __future__ import annotations

from typing import Any

import click

from mt5_exness.cli.commands.health import health
from mt5_exness.cli.commands.account import account_group as account
from mt5_exness.cli.commands.market import market_group as market
from mt5_exness.cli.commands.trading import trade_group as trade
from mt5_exness.cli.commands.system import system
from mt5_exness.logging import setup_logging


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
@click.option("--config", "-c", type=click.Path(exists=True), help="Path to config.yaml")
@click.pass_context
def cli(ctx: click.Context, verbose: bool, config: str | None) -> None:
    """MT5-Exness Trading Automation — CLI tool for automated trading.
    
    Manage MT5 connections, place orders, monitor positions, and access
    market data through the MetaTrader 5 terminal with Exness broker.
    """
    ctx.ensure_object(dict)
    ctx.obj["config_path"] = config
    ctx.obj["verbose"] = verbose

    # Setup logging level via environment if verbose flag is set
    if verbose:
        import os
        os.environ["LOG_LEVEL"] = "DEBUG"

    # Don't call setup_logging here — it's handled by individual commands
    # to allow silent operation unless explicitly invoked


# Register command groups
cli.add_command(health)
cli.add_command(account)
cli.add_command(market)
cli.add_command(trade)
cli.add_command(system)


def main() -> Any:
    """Entry point for the CLI application.

    Can be invoked via:
    - ``mt5`` (console script)
    - ``python -m mt5_exness``
    """
    setup_logging()
    return cli()


if __name__ == "__main__":
    main()
