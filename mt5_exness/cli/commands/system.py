"""Click-based CLI commands for MT5 system administration.

Provides subcommands under the ``system`` group for viewing
configuration, terminal information, log files, and version details.

Usage examples::

    mt5 system config
    mt5 system info
    mt5 system logs --lines 100
    mt5 system logs --follow
    mt5 system version
"""

from __future__ import annotations

import platform
import sys
import time
from pathlib import Path
from typing import Any

import click

from mt5_exness.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_SENSITIVE_KEYS: set[str] = {
    "mt5_password",
    "password",
    "secret",
    "api_key",
    "api_secret",
}

_SYSTEM_CONFIG_DISPLAY_ORDER: list[str] = [
    "mt5_account",
    "mt5_server",
    "mt5_path",
    "mt5_timeout",
    "mt5_enable_auto_connection",
    "reconnection_max_retries",
    "reconnection_base_delay",
    "reconnection_max_delay",
    "log_level",
    "log_format",
    "log_file",
    "symbols_watchlist",
    "symbols_suffixes",
    "trading_max_positions",
    "trading_max_position_size",
    "trading_max_daily_loss",
    "trading_default_slippage",
    "trading_risk_per_trade",
    "api_host",
    "api_port",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mask_sensitive(value: Any) -> str:
    """Mask a sensitive configuration value for safe display.

    Returns ``"****"`` for any non-empty value, preserving the type
    hint for empty/zero values.
    """
    if value is None or value == "" or value == 0:
        return str(value)
    return "****"


def _format_config_value(key: str, value: Any) -> str:
    """Format a configuration value for display, masking sensitive fields.

    Args:
        key: The configuration key name.
        value: The configuration value.

    Returns:
        A display-safe string representation.
    """
    # Check if this key should be masked
    if any(sensitive in key.lower() for sensitive in _SENSITIVE_KEYS):
        return _mask_sensitive(value)

    # Handle list values
    if isinstance(value, list):
        if not value:
            return "[]"
        return ", ".join(str(v) for v in value)

    # Handle dict values
    if isinstance(value, dict):
        if not value:
            return "{}"
        items = ", ".join(f"{k}={v}" for k, v in value.items())
        return f"{{{items}}}"

    return str(value)


def _print_labeled(items: list[tuple[str, str]], indent: int = 4) -> None:
    """Print a list of ``(label, value)`` pairs in aligned columns.

    Args:
        items: Pairs of label strings and their formatted values.
        indent: Number of spaces for left indentation.
    """
    if not items:
        return

    label_width = max(len(label) for label, _ in items) + 1
    prefix = " " * indent

    for label, value in items:
        click.echo(
            f"{prefix}{click.style(label + ':', bold=True):>{label_width}} {value}"
        )


# ---------------------------------------------------------------------------
# System group
# ---------------------------------------------------------------------------


@click.group(name="system")
def system_group() -> None:
    """System administration: config, terminal info, logs, version."""


# ---------------------------------------------------------------------------
# mt5 system config
# ---------------------------------------------------------------------------


@system_group.command(name="config")
@click.option(
    "--show-secrets",
    is_flag=True,
    default=False,
    hidden=True,
    help="Display sensitive values in plaintext (dangerous).",
)
def config_command(show_secrets: bool) -> None:
    """Display the current MT5-Exness configuration.

    Shows all configuration settings from the YAML config file and
    environment variables. Sensitive fields (passwords, secrets) are
    masked by default.
    """
    try:
        from mt5_exness.config.settings import get_settings

        settings = get_settings()
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to load configuration", error=str(exc))
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style(f"Failed to load configuration: {exc}", fg="red"),
            err=True,
        )
        sys.exit(1)

    items: list[tuple[str, str]] = []

    for key in _SYSTEM_CONFIG_DISPLAY_ORDER:
        if not hasattr(settings, key):
            continue

        raw_value = getattr(settings, key)

        # Handle SecretStr for password field
        if hasattr(raw_value, "get_secret_value"):
            raw_value = raw_value.get_secret_value() if show_secrets else "****"

        formatted = _format_config_value(key, raw_value)
        items.append((key, formatted))

    # Also show any extra fields not in the display order
    all_field_names = set(settings.model_fields.keys())
    extra_keys = sorted(all_field_names - set(_SYSTEM_CONFIG_DISPLAY_ORDER))
    for key in extra_keys:
        if not hasattr(settings, key):
            continue
        raw_value = getattr(settings, key)
        if hasattr(raw_value, "get_secret_value"):
            raw_value = raw_value.get_secret_value() if show_secrets else "****"
        formatted = _format_config_value(key, raw_value)
        items.append((key, formatted))

    click.echo()
    click.echo(
        click.style("  MT5-Exness Configuration", bold=True)
    )
    click.echo(
        click.style("  " + "─" * 60, fg="bright_black")
    )
    _print_labeled(items)
    click.echo()


# ---------------------------------------------------------------------------
# mt5 system info
# ---------------------------------------------------------------------------


@system_group.command(name="info")
def info_command() -> None:
    """Display MT5 terminal information.

    Shows terminal name, company, server, build, and connection state.
    Requires an active MT5 connection.
    """
    try:
        from mt5_exness.mt5.initializer import get_terminal_info

        info = get_terminal_info()
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to retrieve terminal info", error=str(exc))
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style(f"Failed to get terminal info: {exc}", fg="red"),
            err=True,
        )
        sys.exit(1)

    if info is None:
        click.echo()
        click.echo(
            click.style("  ⚠ ", fg="yellow", bold=True)
            + click.style(
                "Not connected to MT5 terminal or terminal info unavailable.",
                fg="yellow",
            )
        )
        click.echo(
            click.style("  ℹ ", fg="cyan", bold=True)
            + click.style("Connect first using the appropriate command.", fg="cyan")
        )
        click.echo()
        return

    # Map boolean values to styled strings
    def _bool_style(val: bool | None) -> str:
        if val is True:
            return click.style("Yes", fg="green")
        if val is False:
            return click.style("No", fg="red")
        return click.style("—", fg="bright_black")

    click.echo()
    click.echo(
        click.style("  MT5 Terminal Information", bold=True)
    )
    click.echo(
        click.style("  " + "─" * 60, fg="bright_black")
    )

    items: list[tuple[str, str]] = [
        ("Name", str(info.get("name", "—"))),
        ("Company", str(info.get("company", "—"))),
        ("Server", str(info.get("server", "—"))),
        ("Path", str(info.get("path", "—"))),
        ("Build", str(info.get("build", "—"))),
        ("Trade Allowed", _bool_style(info.get("trade_allowed"))),
        ("DLLs Allowed", _bool_style(info.get("dlls_allowed"))),
        ("Connected", _bool_style(info.get("connected"))),
    ]

    _print_labeled(items)
    click.echo()


# ---------------------------------------------------------------------------
# mt5 system logs
# ---------------------------------------------------------------------------


@system_group.command(name="logs")
@click.option(
    "--lines",
    "-n",
    default=50,
    type=click.IntRange(1, 5000),
    show_default=True,
    help="Number of recent log lines to display.",
)
@click.option(
    "--follow",
    "-f",
    is_flag=True,
    default=False,
    help="Continuously tail the log file (Ctrl+C to stop).",
)
def logs_command(lines: int, follow: bool) -> None:
    """Display recent log file entries.

    Reads the configured log file and shows the most recent entries.
    Use ``--follow`` to continuously tail new entries as they are
    written.
    """
    # Determine the log file path
    try:
        from mt5_exness.config.settings import get_settings

        settings = get_settings()
        log_path = Path(settings.log_file)
    except Exception:  # noqa: BLE001
        log_path = Path("logs/mt5-exness.log")

    if not log_path.exists():
        click.echo()
        click.echo(
            click.style("  ℹ ", fg="cyan", bold=True)
            + click.style(
                f"Log file not found: {log_path}", fg="cyan"
            )
        )
        click.echo(
            click.style("  ", fg="bright_black")
            + click.style(
                "No log entries have been written yet.", fg="bright_black"
            )
        )
        click.echo()
        return

    click.echo()
    click.echo(
        click.style(f"  Log file: {log_path}", bold=True)
    )
    click.echo(
        click.style("  " + "─" * 60, fg="bright_black")
    )

    # Read the last N lines
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            all_lines = f.readlines()
    except OSError as exc:
        logger.error("Failed to read log file", path=str(log_path), error=str(exc))
        click.echo(
            click.style("✗ ", fg="red", bold=True)
            + click.style(f"Failed to read log file: {exc}", fg="red"),
            err=True,
        )
        sys.exit(1)

    tail_lines = all_lines[-lines:] if len(all_lines) > lines else all_lines
    for line in tail_lines:
        click.echo(f"  {line}", nl=False)

    if not follow:
        click.echo(
            click.style(
                f"  (Showing last {len(tail_lines)} of {len(all_lines)} lines)",
                fg="bright_black",
            )
        )
        click.echo()
        return

    # ── Follow mode (tail -f) ──────────────────────────────────────────
    click.echo(
        click.style(
            f"  (Tailing {log_path} — Ctrl+C to stop)",
            fg="bright_black",
        )
    )
    click.echo()

    try:
        # Track the current file size to detect new writes
        file_size = log_path.stat().st_size

        while True:
            current_size = log_path.stat().st_size

            if current_size > file_size:
                with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                    f.seek(file_size)
                    new_lines = f.readlines()

                for new_line in new_lines:
                    click.echo(f"  {new_line}", nl=False)

                file_size = current_size

            time.sleep(0.5)

    except KeyboardInterrupt:
        click.echo()
        click.echo(
            click.style("  Log tail stopped.", fg="bright_black")
        )
        click.echo()


# ---------------------------------------------------------------------------
# mt5 system version
# ---------------------------------------------------------------------------


@system_group.command(name="version")
def version_command() -> None:
    """Display version information for the MT5-Exness package.

    Shows the package version, Python runtime version, and platform
    details.
    """
    try:
        from mt5_exness import __version__ as package_version
    except ImportError:
        package_version = "unknown"

    click.echo()
    click.echo(
        click.style("  MT5-Exness Version Information", bold=True)
    )
    click.echo(
        click.style("  " + "─" * 60, fg="bright_black")
    )

    items: list[tuple[str, str]] = [
        ("Package", click.style(f"mt5-exness v{package_version}", bold=True)),
        ("Python", platform.python_version()),
        ("Platform", platform.platform()),
        ("System", f"{platform.system()} ({platform.release()})"),
        ("Architecture", platform.machine()),
    ]

    _print_labeled(items)
    click.echo()


# ── Register the group under the name expected by cli/__init__.py ────────

system = system_group
