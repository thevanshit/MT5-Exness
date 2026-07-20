"""MT5 connection health monitoring and diagnostics.

Provides a :class:`HealthMonitor` for periodic connection health checks
and a :class:`HealthStatus` dataclass for structured status reporting.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from mt5_exness.logging import get_logger

if TYPE_CHECKING:
    from mt5_exness.mt5.connector import MT5Connector

logger = get_logger(__name__)


@dataclass
class HealthStatus:
    """Connection health status data.

    Attributes:
        status: One of ``"healthy"``, ``"degraded"``, ``"disconnected"``,
            or ``"error"``.
        initialized: Whether the MT5 terminal is initialised.
        connected: Whether logged in to the trade server.
        server: Broker server name, if available.
        account: Trading account number, if connected.
        balance: Account balance, if connected.
        equity: Account equity, if connected.
        latency_ms: Approximate connection latency in milliseconds.
        uptime_seconds: Seconds since the last connection was established.
        last_check: Unix timestamp of the last health check.
        error: Error message if the last check failed.
    """

    status: str = "disconnected"
    initialized: bool = False
    connected: bool = False
    server: str | None = None
    account: int | None = None
    balance: float | None = None
    equity: float | None = None
    latency_ms: float | None = None
    uptime_seconds: float | None = None
    last_check: float = field(default_factory=time.time)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dictionary.

        Returns:
            Dictionary representation of the health status.
        """
        return {
            "status": self.status,
            "initialized": self.initialized,
            "connected": self.connected,
            "server": self.server,
            "account": self.account,
            "balance": self.balance,
            "equity": self.equity,
            "latency_ms": self.latency_ms,
            "uptime_seconds": self.uptime_seconds,
            "last_check": self.last_check,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HealthStatus:
        """Create a HealthStatus from a dictionary.

        Args:
            data: Dictionary produced by :meth:`to_dict`.

        Returns:
            A new :class:`HealthStatus` instance.
        """
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class HealthMonitor:
    """Periodic health monitoring for MT5 connection.

    Tracks connection status over time and provides diagnostic
    information such as uptime and latency.

    Args:
        connector: An :class:`MT5Connector <mt5_exness.mt5.connector.MT5Connector>`
            instance to monitor.
    """

    def __init__(self, connector: MT5Connector) -> None:
        self._connector = connector
        self._connected_since: float | None = None
        self._last_health: HealthStatus = HealthStatus()

    def check(self) -> HealthStatus:
        """Perform a health check and return the current status.

        Queries the underlying connector's :meth:`~MT5Connector.health_check`
        and augments the result with uptime and equity tracking.

        Returns:
            Current :class:`HealthStatus`.
        """
        try:
            health = self._connector.health_check()

            status = HealthStatus(
                status=health.get("status", "disconnected"),
                initialized=health.get("initialized", False),
                connected=health.get("connected", False),
                server=health.get("server"),
                account=health.get("account"),
                balance=health.get("balance"),
                last_check=time.time(),
            )

            # Track uptime
            if status.connected:
                if self._connected_since is None:
                    self._connected_since = time.time()
                status.uptime_seconds = time.time() - self._connected_since

                # Get equity when connected
                status.equity = self._fetch_equity()
            else:
                self._connected_since = None

            self._last_health = status
            return status

        except Exception as e:
            status = HealthStatus(
                status="error",
                error=str(e),
                last_check=time.time(),
            )
            self._last_health = status
            return status

    def _fetch_equity(self) -> float | None:
        """Fetch account equity from MT5.

        Returns:
            Current equity value, or ``None`` if unavailable.
        """
        try:
            import MetaTrader5 as mt5  # noqa: PLC0415

            account_info = mt5.account_info()
            if account_info is not None:
                return account_info.equity
        except Exception:
            pass
        return None

    @property
    def last_status(self) -> HealthStatus:
        """Return the most recent health check result."""
        return self._last_health

    def is_healthy(self) -> bool:
        """Quick check whether the connection is currently healthy.

        Returns:
            ``True`` if the last status was ``"healthy"``.
        """
        return self._last_health.status == "healthy"
