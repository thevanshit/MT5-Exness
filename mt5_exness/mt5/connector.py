"""MT5 terminal connector with connection lifecycle management.

Provides thread-safe singleton access to the MetaTrader5 terminal with
automatic reconnection, exponential backoff, health monitoring, and
context manager support.
"""

from __future__ import annotations

import time
from threading import Lock
from typing import Any

from mt5_exness.config import get_settings
from mt5_exness.config.settings import MTSettings
from mt5_exness.exceptions import (
    AuthenticationError,
    ConnectionError,
    MT5Operation,
)
from mt5_exness.logging import get_logger

logger = get_logger(__name__)

# -------------------------------------------------------------------
# Graceful MetaTrader5 import — allows import on systems without MT5
# -------------------------------------------------------------------
try:
    import MetaTrader5 as mt5  # type: ignore[import-untyped]

    _HAS_MT5 = True
except ImportError:
    _HAS_MT5 = False
    mt5 = None  # type: ignore[assignment]
    logger.warning(
        "MetaTrader5 package not installed — MT5 operations will fail at runtime. "
        "Install with: pip install MetaTrader5"
    )

# -------------------------------------------------------------------
# Module-level singleton
# -------------------------------------------------------------------
_connector_instance: MT5Connector | None = None
_connector_lock = Lock()


def _ensure_mt5_available() -> None:
    """Raise ConnectionError if MetaTrader5 package is not installed."""
    if not _HAS_MT5 or mt5 is None:
        raise ConnectionError(
            message="MetaTrader5 package is not installed",
            details={
                "action": "install",
                "command": "pip install MetaTrader5",
            },
        )


class MT5Connector:
    """Thread-safe MT5 connector with auto-reconnection and health monitoring.

    Manages the full lifecycle of an MT5 terminal connection:
    initialize -> login -> health check -> reconnection -> shutdown.

    This class is a thread-safe singleton. Use :func:`get_connector` to access it.

    Args:
        settings: :class:`MTSettings` instance. If ``None``, uses
            :func:`get_settings() <mt5_exness.config.get_settings>`.

    Example:
        with MT5Connector() as conn:
            if conn.is_healthy():
                print("Connected to MT5")
    """

    def __init__(self, settings: MTSettings | None = None):
        self._settings = settings or get_settings()
        self._initialized = False
        self._connected = False
        self._shutdown = False
        self._lock = Lock()

    # ── Lifecycle ──────────────────────────────────────────────────

    def initialize(self) -> bool:
        """Initialize MT5 terminal connection.

        Calls ``mt5.initialize()`` with the configured path and timeout.

        Returns:
            ``True`` if initialization succeeded.

        Raises:
            ConnectionError: If the MetaTrader5 package is not installed
                or initialization fails.
        """
        _ensure_mt5_available()

        with self._lock:
            if self._initialized:
                return True

            with MT5Operation("initialize", ConnectionError, logger=logger):
                path = self._settings.mt5_path or None
                timeout = self._settings.mt5_timeout

                logger.info(
                    "Initializing MT5 connection",
                    server=self._settings.mt5_server,
                    timeout=timeout,
                )

                result = mt5.initialize(
                    path=path,
                    timeout=timeout,
                )

                if not result:
                    error = mt5.last_error()
                    error_desc = error[1] if error and len(error) > 1 else "Unknown error"
                    error_code = error[0] if error else None
                    raise ConnectionError(
                        message=f"MT5 initialization failed: {error_desc}",
                        details={
                            "error_code": error_code,
                            "error_description": error_desc,
                            "server": self._settings.mt5_server,
                        },
                    )

                self._initialized = True
                self._shutdown = False  # reset so subsequent shutdown() actually runs
                logger.info("MT5 terminal initialized successfully")
                return True

    def login(self) -> bool:
        """Login to MT5 trade server.

        Calls ``mt5.login()`` with account credentials from settings.
        Must be called after :meth:`initialize`.

        Returns:
            ``True`` if login succeeded.

        Raises:
            ConnectionError: If not initialized or the MetaTrader5 package
                is not installed.
            AuthenticationError: If login credentials are invalid.
        """
        _ensure_mt5_available()

        with self._lock:
            if not self._initialized:
                raise ConnectionError(
                    message="Cannot login: MT5 not initialized",
                    details={"action": "initialize_first"},
                )

            if self._connected:
                return True

            with MT5Operation("login", AuthenticationError, logger=logger):
                account = self._settings.mt5_account
                password = self._settings.mt5_password.get_secret_value()
                server = self._settings.mt5_server

                logger.info(
                    "Logging in to MT5",
                    account=account,
                    server=server,
                )

                result = mt5.login(
                    login=account,
                    password=password,
                    server=server,
                    timeout=self._settings.mt5_timeout,
                )

                if not result:
                    error = mt5.last_error()
                    error_code = error[0] if error else 0
                    error_msg = error[1] if error else "Unknown error"

                    # Map common MT5 error codes to domain exceptions
                    # 2..5, 25 = authentication / authorisation errors
                    if error_code in (2, 3, 4, 5, 25):
                        raise AuthenticationError(
                            message=f"Login failed: {error_msg}",
                            details={
                                "error_code": error_code,
                                "account": account,
                                "server": server,
                            },
                        )
                    else:
                        raise ConnectionError(
                            message=f"Login failed: {error_msg}",
                            details={
                                "error_code": error_code,
                                "account": account,
                                "server": server,
                            },
                        )

                self._connected = True
                logger.info(
                    "Logged in successfully",
                    account=account,
                    server=server,
                )
                return True

    def shutdown(self) -> None:
        """Shut down MT5 connection safely.

        Calls ``mt5.shutdown()`` and resets internal state.
        Safe to call multiple times (idempotent).
        """
        _ensure_mt5_available()

        with self._lock:
            if self._shutdown:
                return

            logger.info("Shutting down MT5 connection")
            try:
                mt5.shutdown()
            except Exception as e:
                logger.error("Error during MT5 shutdown", error=str(e))

            self._initialized = False
            self._connected = False
            self._shutdown = True
            logger.info("MT5 connection shut down")

    def connect(self) -> bool:
        """Full connect sequence: initialize + login.

        Performs the complete connection lifecycle including automatic
        reconnection with exponential backoff on failure.

        When successful, returns ``True``. Raises the last error if all
        retry attempts are exhausted.

        Returns:
            ``True`` if connected successfully.

        Raises:
            ConnectionError: If connection fails after all retries.
            AuthenticationError: If credentials are invalid.
        """
        if self.is_healthy():
            return True

        max_retries = self._settings.reconnection_max_retries
        base_delay = self._settings.reconnection_base_delay
        max_delay = self._settings.reconnection_max_delay

        last_error: Exception | None = None

        for attempt in range(1, max_retries + 1):
            try:
                self.shutdown()
                time.sleep(0.5)  # Brief pause before reconnect

                self.initialize()
                self.login()

                logger.info(
                    "Connected to MT5",
                    attempt=attempt,
                    account=self._settings.mt5_account,
                    server=self._settings.mt5_server,
                )
                return True

            except (ConnectionError, AuthenticationError) as e:
                last_error = e
                if attempt < max_retries:
                    delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
                    logger.warning(
                        f"Connection attempt {attempt}/{max_retries} failed",
                        error=str(e),
                        next_retry_delay=delay,
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        f"All {max_retries} connection attempts failed",
                        error=str(e),
                    )

        if last_error:
            raise last_error
        return False

    # ── Health ──────────────────────────────────────────────────────

    def is_initialized(self) -> bool:
        """Check if the MT5 terminal is initialised.

        Returns:
            ``True`` if the terminal is initialised and reachable.
        """
        if not _HAS_MT5:
            return False
        with self._lock:
            try:
                return self._initialized and mt5.terminal_info() is not None
            except Exception:
                return False

    def is_connected(self) -> bool:
        """Check if logged in and connected to the trade server.

        Returns:
            ``True`` if logged in and account info is available.
        """
        if not _HAS_MT5:
            return False
        with self._lock:
            if not self._initialized:
                return False
            if not self._connected:
                return False
            try:
                info = mt5.account_info()
                return info is not None
            except Exception:
                return False

    def is_healthy(self) -> bool:
        """Full health check: initialised + connected + responsive.

        Returns:
            ``True`` if the connection is fully healthy.
        """
        return self.is_initialized() and self.is_connected()

    def health_check(self) -> dict[str, Any]:
        """Get detailed connection health status.

        Returns:
            Dictionary with the following keys:

            - ``status`` (str): ``"healthy"``, ``"degraded"``, ``"disconnected"``, or ``"error"``
            - ``initialized`` (bool)
            - ``connected`` (bool)
            - ``server`` (str | None)
            - ``account`` (int | None)
            - ``balance`` (float | None)
            - ``latency_ms`` (float | None)
        """
        result: dict[str, Any] = {
            "initialized": False,
            "connected": False,
            "server": None,
            "account": None,
            "balance": None,
            "latency_ms": None,
        }

        if not _HAS_MT5:
            result["status"] = "disconnected"
            result["error"] = "MetaTrader5 package not installed"
            return result

        try:
            # Check initialization
            if not self._initialized:
                result["status"] = "disconnected"
                return result

            result["initialized"] = True

            # Check terminal info
            terminal = mt5.terminal_info()
            if terminal is not None:
                result["server"] = terminal.company

            # Check connection via account info
            account = mt5.account_info()
            if account is not None and self._connected:
                result["connected"] = True
                result["account"] = account.login
                result["balance"] = account.balance
                result["status"] = "healthy"
            else:
                result["status"] = "degraded"

        except Exception as e:
            logger.error("Health check failed", error=str(e))
            result["status"] = "error"
            result["error"] = str(e)

        return result

    # ── Context Manager ─────────────────────────────────────────────

    def __enter__(self) -> MT5Connector:
        """Context manager entry — auto-connect if enabled in settings.

        Returns:
            The connector instance.
        """
        if self._settings.mt5_enable_auto_connection:
            self.connect()
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        """Context manager exit — auto-shutdown."""
        self.shutdown()

    # ── Properties ─────────────────────────────────────────────────

    @property
    def settings(self) -> MTSettings:
        """Return the connector's settings instance."""
        return self._settings


# ── Module-level convenience API ────────────────────────────────────


def get_connector() -> MT5Connector:
    """Get or create the global MT5Connector singleton.

    Thread-safe singleton factory. Subsequent calls return the same
    instance until :func:`close_connector` is called.

    Returns:
        The global :class:`MT5Connector` instance.
    """
    global _connector_instance
    if _connector_instance is None:
        with _connector_lock:
            if _connector_instance is None:
                _connector_instance = MT5Connector()
    return _connector_instance


def ensure_connected() -> bool:
    """Ensure MT5 is connected, attempting reconnect if needed.

    Convenience function that gets the global connector and ensures
    a healthy connection.

    Returns:
        ``True`` if connected successfully.
    """
    conn = get_connector()
    if not conn.is_healthy():
        return conn.connect()
    return True


def close_connector() -> None:
    """Close and clear the global connector singleton.

    Shuts down the MT5 connection and resets the singleton so that
    a subsequent call to :func:`get_connector` creates a fresh instance.
    """
    global _connector_instance
    with _connector_lock:
        if _connector_instance is not None:
            _connector_instance.shutdown()
            _connector_instance = None
