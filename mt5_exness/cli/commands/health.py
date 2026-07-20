"""CLI commands for MT5 connection health monitoring via Click.

Provides three subcommands under the ``health`` group:

- **check**  — Quick one-shot health check with colour-coded output.
- **status** — Detailed health status displayed as a formatted table.
- **monitor** — Continuous polling loop with configurable interval and count.
"""

from __future__ import annotations

import signal
import sys
import time
from typing import Any

import click

from mt5_exness.logging import get_logger

logger = get_logger(__name__)

# -------------------------------------------------------------------
# Graceful MetaTrader5 import — allows CLI import without MT5 installed
# -------------------------------------------------------------------
try:
    import MetaTrader5 as mt5  # type: ignore[import-untyped]

    _HAS_MT5 = True
except ImportError:
    _HAS_MT5 = False
    mt5 = None  # type: ignore[assignment]


# -------------------------------------------------------------------
# Colour helpers
# -------------------------------------------------------------------

_STATUS_COLOURS: dict[str, str] = {
    "healthy": "green",
    "degraded": "yellow",
    "disconnected": "red",
    "error": "red",
}


def _status_style(status: str, text: str | None = None) -> str:
    """Return a Click-styled string colourised by health status.

    Args:
        status: One of ``"healthy"``, ``"degraded"``, ``"disconnected"``,
            or ``"error"``.
        text: Optional display text. Defaults to the status itself.

    Returns:
        A colourised string (via ``click.style``).
    """
    colour = _STATUS_COLOURS.get(status, "white")
    display = text if text is not None else status
    return click.style(display, fg=colour, bold=True)


def _value_or_dash(val: Any, fmt: str = "{}") -> str:
    """Return a formatted value or an em-dash if ``None``."""
    if val is None:
        return "—"
    return fmt.format(val)


def _fmt_timestamp(ts: float | None) -> str:
    """Format a unix timestamp to ``HH:MM:SS`` or return em-dash."""
    if ts is None:
        return "—"
    return time.strftime("%H:%M:%S", time.localtime(ts))


# -------------------------------------------------------------------
# Shared helpers
# -------------------------------------------------------------------


def _check_mt5_available() -> bool:
    """Print an error and return ``False`` if MetaTrader5 is not installed.

    Returns:
        ``True`` if MT5 is available, ``False`` otherwise.
    """
    if not _HAS_MT5:
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style("MetaTrader5 package is not installed.", fg="red")
        )
        click.echo(
            click.style("  Install it with:", fg="yellow")
            + click.style(" pip install MetaTrader5", bold=True)
        )
        return False
    return True


def _get_connector_and_check() -> dict[str, Any] | None:
    """Retrieve the global connector and run a health check.

    Returns:
        Health-check dictionary, or ``None`` if MT5 is unavailable.

    The caller should ``return`` or exit when ``None`` is received.
    """
    if not _check_mt5_available():
        return None

    try:
        from mt5_exness.mt5.connector import get_connector

        connector = get_connector()
        health_data = connector.health_check()
        return health_data
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to run health check via connector", error=str(exc))
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style(f"Health check failed: {exc}", fg="red")
        )
        return None


# -------------------------------------------------------------------
# health group
# -------------------------------------------------------------------


@click.group(name="health")
def health() -> None:
    """MT5 connection health monitoring and diagnostics.

    Provides subcommands for checking connection status, viewing
    detailed diagnostics, and continuously monitoring health.
    """
    pass  # Group entry point — no action by itself


# -------------------------------------------------------------------
# health check
# -------------------------------------------------------------------


@health.command(name="check")
def check() -> None:
    """Perform a quick MT5 connection health check.

    Displays colour-coded output showing status, initialisation,
    connection state, server, account, balance, and latency.
    """
    health_data = _get_connector_and_check()
    if health_data is None:
        sys.exit(1)

    status = health_data.get("status", "error")

    # ── Header ──────────────────────────────────────────────────────
    icon = "✓" if status == "healthy" else "!"
    styled_status = _status_style(status, text=f"{icon} Status: {status}")
    click.echo(f"\n  {styled_status}")
    click.echo()

    # ── Fields ──────────────────────────────────────────────────────
    lines = [
        ("Initialized", _value_or_dash(health_data.get("initialized"))),
        ("Connected", _value_or_dash(health_data.get("connected"))),
        ("Server", _value_or_dash(health_data.get("server"))),
        ("Account", _value_or_dash(health_data.get("account"))),
        ("Balance", _value_or_dash(health_data.get("balance"), "{:.2f}")),
        ("Latency", _value_or_dash(health_data.get("latency_ms"), "{} ms")),
    ]

    for label, value in lines:
        click.echo(f"    {click.style(label + ':', bold=True):>16} {value}")

    # ── Error detail ────────────────────────────────────────────────
    error_msg = health_data.get("error")
    if error_msg:
        click.echo(f"    {click.style('Error:', bold=True):>16} {error_msg}")

    # ── Advice ──────────────────────────────────────────────────────
    if status == "disconnected":
        click.echo()
        click.echo(
            click.style("  ℹ ", fg="cyan", bold=True)
            + click.style(
                "Not connected to MT5. Try running:", fg="cyan"
            )
        )
        click.echo(
            click.style("      mt5 connect", bold=True)
        )
    elif status == "degraded":
        click.echo()
        click.echo(
            click.style("  ⚠ ", fg="yellow", bold=True)
            + click.style(
                "Connection is degraded — terminal info unavailable.", fg="yellow"
            )
        )

    click.echo()


# -------------------------------------------------------------------
# health status
# -------------------------------------------------------------------


@health.command(name="status")
def status_cmd() -> None:
    """Show detailed MT5 connection health status.

    Creates a ``HealthMonitor`` instance, runs a full check, and
    displays all diagnostic fields as a formatted table.
    """
    # Ensure MT5 is available
    if not _check_mt5_available():
        sys.exit(1)

    try:
        from mt5_exness.mt5.connector import get_connector
        from mt5_exness.mt5.health import HealthMonitor

        connector = get_connector()
        monitor = HealthMonitor(connector)
        result = monitor.check()
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to run detailed health status", error=str(exc))
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style(f"Status check failed: {exc}", fg="red")
        )
        sys.exit(1)

    # ── Header ──────────────────────────────────────────────────────
    styled_status = _status_style(
        result.status, text=f"{'✓' if result.status == 'healthy' else '!'} Status: {result.status}"
    )
    click.echo(f"\n  {styled_status}")
    click.echo()

    # ── Table ───────────────────────────────────────────────────────
    rows = [
        ("Status", _status_style(result.status)),
        ("Initialized", _value_or_dash(result.initialized)),
        ("Connected", _value_or_dash(result.connected)),
        ("Server", _value_or_dash(result.server)),
        ("Account", _value_or_dash(result.account)),
        ("Balance", _value_or_dash(result.balance, "{:.2f}")),
        ("Equity", _value_or_dash(result.equity, "{:.2f}")),
        ("Latency", _value_or_dash(result.latency_ms, "{} ms")),
        ("Uptime", _value_or_dash(result.uptime_seconds, "{:.0f} s")),
        ("Last Check", _fmt_timestamp(result.last_check)),
    ]

    label_width = max(len(label) for label, _ in rows) + 1

    for label, value in rows:
        click.echo(
            f"    {click.style(label + ':', bold=True):>{label_width}} {value}"
        )

    if result.error:
        click.echo(
            f"    {click.style('Error:', bold=True):>{label_width}} "
            + click.style(result.error, fg="red")
        )

    click.echo()


# -------------------------------------------------------------------
# health monitor
# -------------------------------------------------------------------


@health.command(name="monitor")
@click.option(
    "--interval",
    "-i",
    default=5,
    type=int,
    show_default=True,
    help="Polling interval in seconds between health checks.",
)
@click.option(
    "--count",
    "-c",
    default=0,
    type=int,
    show_default=True,
    help="Number of checks to perform before stopping (0 = unlimited).",
)
def monitor(interval: int, count: int) -> None:
    """Continuously monitor MT5 connection health.

    Polls the MT5 connection health at regular intervals and prints
    timestamped status lines. Press Ctrl+C to stop gracefully.
    """
    if not _check_mt5_available():
        sys.exit(1)

    if interval < 1:
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style("Interval must be at least 1 second.", fg="red")
        )
        sys.exit(1)

    try:
        from mt5_exness.mt5.connector import get_connector
        from mt5_exness.mt5.health import HealthMonitor

        connector = get_connector()
        monitor_instance = HealthMonitor(connector)
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to initialise health monitor", error=str(exc))
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style(f"Monitor initialisation failed: {exc}", fg="red")
        )
        sys.exit(1)

    # ── Monitoring loop ────────────────────────────────────────────
    checks_done = 0
    running = True

    def _handle_sigint(*_: object) -> None:
        """Graceful Ctrl+C handler."""
        nonlocal running
        running = False

    original_sigint = signal.signal(signal.SIGINT, _handle_sigint)

    click.echo()
    click.echo(
        click.style("  MT5 Health Monitor", bold=True)
        + click.style(f"  (interval={interval}s, ", fg="bright_black")
        + click.style(
            "unlimited" if count == 0 else f"count={count}",
            fg="bright_black",
        )
        + click.style(")", fg="bright_black")
    )
    click.echo(
        click.style("  " + "─" * 60, fg="bright_black")
    )

    try:
        while running:
            if count > 0 and checks_done >= count:
                break

            try:
                result = monitor_instance.check()
            except Exception as exc:  # noqa: BLE001
                logger.error("Health check iteration failed", error=str(exc))
                timestamp = time.strftime("%H:%M:%S")
                click.echo(
                    f"  {click.style(timestamp, fg='bright_black')} "
                    + click.style("✗ ", fg="red", bold=True)
                    + click.style(f"Check error: {exc}", fg="red")
                )
                checks_done += 1
                if running and (count == 0 or checks_done < count):
                    time.sleep(interval)
                continue

            timestamp = time.strftime("%H:%M:%S")
            status_icon = "✓" if result.status == "healthy" else "!"
            status_colour = _STATUS_COLOURS.get(result.status, "white")

            parts = [
                click.style(timestamp, fg="bright_black"),
                click.style(f"{status_icon}", fg=status_colour, bold=True),
                click.style(f"{result.status:>14}", fg=status_colour, bold=True),
            ]

            # Append key metrics when available
            if result.status == "healthy":
                parts.append(
                    click.style(f" | acc: {result.account}", fg="cyan")
                )
                parts.append(
                    click.style(
                        f"bal: {_value_or_dash(result.balance, '{:.2f}')}",
                        fg="green",
                    )
                )
                parts.append(
                    click.style(
                        f"eq: {_value_or_dash(result.equity, '{:.2f}')}",
                        fg="green",
                    )
                )
                parts.append(
                    click.style(
                        f"lat: {_value_or_dash(result.latency_ms, '{} ms')}",
                        fg="bright_black",
                    )
                )
            elif result.status == "degraded":
                parts.append(click.style(" | connected but degraded", fg="yellow"))
            elif result.status == "disconnected":
                parts.append(click.style(" | not connected to MT5", fg="red"))

            click.echo("  " + " ".join(parts))

            checks_done += 1

            # Wait before next iteration unless this was the last one
            if running and (count == 0 or checks_done < count):
                time.sleep(interval)

    except KeyboardInterrupt:
        # Catch any missed interrupt (should be handled by signal handler)
        running = False

    finally:
        signal.signal(signal.SIGINT, original_sigint)

    # ── Summary ──────────────────────────────────────────────────────
    click.echo(
        click.style("  " + "─" * 60, fg="bright_black")
    )
    click.echo(
        click.style(
            f"  Monitor stopped after {checks_done} check(s).",
            fg="bright_black",
        )
    )
    click.echo()
