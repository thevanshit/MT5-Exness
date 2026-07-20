"""MT5 terminal connector for Exness trading automation.

Provides connection lifecycle management (initialize/login/shutdown),
health monitoring, automatic reconnection with exponential backoff,
and thread-safe singleton access to the MetaTrader5 terminal.
"""

from mt5_exness.mt5.connector import (
    MT5Connector,
    close_connector,
    ensure_connected,
    get_connector,
)
from mt5_exness.mt5.health import HealthMonitor, HealthStatus
from mt5_exness.mt5.initializer import detect_terminal_path, get_terminal_info

__all__ = [
    "MT5Connector",
    "get_connector",
    "ensure_connected",
    "close_connector",
    "detect_terminal_path",
    "get_terminal_info",
    "HealthMonitor",
    "HealthStatus",
]
