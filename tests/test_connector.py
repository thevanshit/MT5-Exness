"""Comprehensive tests for mt5_exness.mt5 connector, health, and initializer modules.

Uses ``tests.mocks.mt5_mock`` via ``sys.modules`` patching to simulate the
MetaTrader5 package without a real terminal.

Test coverage:
    - MT5Connector lifecycle (initialize, login, shutdown, connect)
    - Retry / exponential backoff on connection failures
    - Health & status reporting (is_initialized, is_connected, is_healthy,
      health_check, HealthMonitor, HealthStatus)
    - Singleton management (get_connector, close_connector)
    - Initializer helpers (detect_terminal_path, get_terminal_info)
    - Edge cases (MT5 not installed, thread safety, None terminal_info)
"""

from __future__ import annotations

import sys
import threading
import time as time_module
from typing import Any

import pytest
from pydantic import SecretStr

# ═══════════════════════════════════════════════════════════════════════
# Mock MetaTrader5 *before* importing project modules
# ═══════════════════════════════════════════════════════════════════════
import tests.mocks.mt5_mock as mt5_mock  # isort: skip  # noqa: E402

sys.modules["MetaTrader5"] = mt5_mock  # noqa: E402

# Now safe to import project modules
from mt5_exness.config.settings import MTSettings  # noqa: E402
from mt5_exness.exceptions import AuthenticationError, ConnectionError  # noqa: E402
from mt5_exness.mt5.connector import (  # noqa: E402
    MT5Connector,
    close_connector,
    ensure_connected,
    get_connector,
)
from mt5_exness.mt5.health import HealthMonitor, HealthStatus  # noqa: E402
from mt5_exness.mt5.initializer import detect_terminal_path, get_terminal_info  # noqa: E402

# Also hold a reference to the connector module so we can monkey-patch its
# _HAS_MT5 / mt5 attributes for the "MT5 not installed" test.
import mt5_exness.mt5.connector as _connector_mod  # noqa: E402

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _reset_mock() -> None:
    """Reset the MT5 mock to default state before every test."""
    mt5_mock.reset()


@pytest.fixture
def settings() -> MTSettings:
    """Return a minimal valid MTSettings instance with short retry params."""
    return MTSettings(
        mt5_account=12345678,
        mt5_password=SecretStr("test_password"),
        mt5_server="Exness-MT5Trial",
        mt5_timeout=60000,
        mt5_path="",
        mt5_enable_auto_connection=False,
        reconnection_max_retries=3,
        reconnection_base_delay=0.1,
        reconnection_max_delay=1.0,
    )


@pytest.fixture
def connector(settings: MTSettings) -> MT5Connector:
    """Return a fresh MT5Connector instance."""
    return MT5Connector(settings)


@pytest.fixture
def connected_connector(connector: MT5Connector) -> MT5Connector:
    """Return an MT5Connector that is already initialised and logged in."""
    connector.initialize()
    connector.login()
    return connector


# ═══════════════════════════════════════════════════════════════════════
# MT5Connector
# ═══════════════════════════════════════════════════════════════════════


class TestMT5Connector:
    """Lifecycle and state management of MT5Connector."""

    # -- Initial state --------------------------------------------------

    def test_initializer(self, connector: MT5Connector) -> None:
        """✅ Connector default state after construction."""
        # Arrange / Act  (connector fixture provides the instance)

        # Assert
        assert connector.is_initialized() is False
        assert connector.is_connected() is False
        assert connector._shutdown is False

    # -- initialize -----------------------------------------------------

    def test_initialize_success(self, connector: MT5Connector) -> None:
        """✅ initialize() returns True and marks terminal as initialised."""
        # Act
        result = connector.initialize()

        # Assert
        assert result is True
        assert connector.is_initialized() is True

    def test_initialize_idempotent(self, connector: MT5Connector) -> None:
        """✅ Calling initialize() twice returns True without error."""
        # Act
        first = connector.initialize()
        second = connector.initialize()

        # Assert
        assert first is True
        assert second is True
        assert connector.is_initialized() is True

    def test_initialize_failure(self, connector: MT5Connector) -> None:
        """❌ When mt5.initialize() returns False, raise ConnectionError."""
        # Arrange
        mt5_mock.configure(initialize=False)

        # Act / Assert
        with pytest.raises(ConnectionError, match="MT5 initialization failed"):
            connector.initialize()

        # State remains unchanged
        assert connector.is_initialized() is False

    # -- login ----------------------------------------------------------

    def test_login_success(self, connected_connector: MT5Connector) -> None:
        """✅ login() succeeds after initialisation."""
        # Arrange / Act  (connected_connector fixture)

        # Assert
        assert connected_connector.is_connected() is True

    def test_login_without_initialize(self, connector: MT5Connector) -> None:
        """❌ login() before initialize() raises ConnectionError."""
        # Act / Assert
        with pytest.raises(ConnectionError, match="Cannot login: MT5 not initialized"):
            connector.login()

    def test_login_idempotent(self, connector: MT5Connector) -> None:
        """✅ Calling login() twice returns True after successful login."""
        # Arrange
        connector.initialize()

        # Act
        first = connector.login()
        second = connector.login()

        # Assert
        assert first is True
        assert second is True
        assert connector.is_connected() is True

    def test_login_failure_auth(self, connector: MT5Connector) -> None:
        """❌ Wrong password raises AuthenticationError (error_code 2)."""
        # Arrange
        connector.initialize()
        mt5_mock._state.set_error(2, "Invalid account or password")
        mt5_mock.configure(login=False)

        # Act / Assert
        with pytest.raises(AuthenticationError, match="Login failed"):
            connector.login()

        assert connector.is_connected() is False

    @pytest.mark.parametrize("error_code", [3, 4, 5, 25])
    def test_login_failure_auth_codes(
        self, connector: MT5Connector, error_code: int
    ) -> None:
        """❌ Login with error codes 3,4,5,25 also raises AuthenticationError."""
        # Arrange
        connector.initialize()
        mt5_mock._state.set_error(error_code, "Auth error")
        mt5_mock.configure(login=False)

        # Act / Assert
        with pytest.raises(AuthenticationError):
            connector.login()

    def test_login_failure_connection(
        self, connector: MT5Connector
    ) -> None:
        """❌ Login failure with a non-auth error code raises ConnectionError."""
        # Arrange
        connector.initialize()
        mt5_mock._state.set_error(6, "Server timeout")  # 6 is not auth
        mt5_mock.configure(login=False)

        # Act / Assert
        with pytest.raises(ConnectionError, match="Login failed"):
            connector.login()

    # -- shutdown -------------------------------------------------------

    def test_shutdown(self, connected_connector: MT5Connector) -> None:
        """✅ shutdown() disconnects and resets internal state."""
        # Arrange
        assert connected_connector.is_connected() is True

        # Act
        connected_connector.shutdown()

        # Assert
        assert connected_connector.is_initialized() is False
        assert connected_connector.is_connected() is False
        assert connected_connector._shutdown is True

    def test_shutdown_idempotent(self, connector: MT5Connector) -> None:
        """✅ Calling shutdown() twice is safe and does not raise."""
        # Arrange
        connector.initialize()
        connector.shutdown()

        # Act (should not raise)
        connector.shutdown()

        # Assert
        assert connector._shutdown is True
        assert connector.is_initialized() is False

    # -- connect --------------------------------------------------------

    def test_connect_full_cycle(self, connector: MT5Connector) -> None:
        """✅ Full connect cycle: initialize + login succeeds."""
        # Act
        result = connector.connect()

        # Assert
        assert result is True
        assert connector.is_initialized() is True
        assert connector.is_connected() is True

    def test_connect_with_retry(
        self, connector: MT5Connector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ connect() recovers after transient initialize failures."""
        # Arrange — make initialize fail the first two times
        mt5_mock.reset()
        attempt_count: list[int] = [0]
        original_initialize = mt5_mock.initialize

        def _flaky_initialize(
            path: str | None = None,
            login: int | None = None,
            password: str | None = None,
            server: str | None = None,
            timeout: int | None = None,
        ) -> bool:
            attempt_count[0] += 1
            if attempt_count[0] <= 2:
                # Simulate a failed initialization
                mt5_mock._state.set_error(1, "Transient error")
                return False
            return original_initialize(
                path=path,
                login=login,
                password=password,
                server=server,
                timeout=timeout,
            )

        monkeypatch.setattr(mt5_mock, "initialize", _flaky_initialize)
        monkeypatch.setattr(time_module, "sleep", lambda _s: None)  # no real wait

        # Act
        result = connector.connect()

        # Assert
        assert result is True
        assert connector.is_connected() is True
        assert attempt_count[0] == 3  # 2 failures + 1 success

    def test_connect_all_retries_exhausted(
        self, connector: MT5Connector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ connect() raises ConnectionError when all retries fail."""
        # Arrange
        mt5_mock.configure(initialize=False)
        monkeypatch.setattr(time_module, "sleep", lambda _s: None)

        # Act / Assert
        with pytest.raises(ConnectionError, match="MT5 initialization failed"):
            connector.connect()

        assert connector.is_connected() is False

    def test_connect_when_already_healthy(
        self, connected_connector: MT5Connector
    ) -> None:
        """✅ connect() returns True immediately when already healthy."""
        # Act
        result = connected_connector.connect()

        # Assert — no re-initialisation occurs
        assert result is True

    # -- is_initialized / is_connected / is_healthy ---------------------

    def test_is_initialized(self, connector: MT5Connector) -> None:
        """✅ is_initialized() reflects the terminal state."""
        # Assert — before init
        assert connector.is_initialized() is False

        connector.initialize()
        assert connector.is_initialized() is True

        connector.shutdown()
        assert connector.is_initialized() is False

    def test_is_initialized_when_terminal_info_none(
        self, connected_connector: MT5Connector
    ) -> None:
        """❌ is_initialized() returns False when terminal_info() is None."""
        # Arrange
        mt5_mock.configure(terminal_info=None)

        # Act / Assert
        assert connected_connector.is_initialized() is False

    def test_is_connected(self, connector: MT5Connector) -> None:
        """✅ is_connected() reflects login state."""
        # Assert — before init
        assert connector.is_connected() is False

        connector.initialize()
        # After init but before login
        assert connector.is_connected() is False

        connector.login()
        assert connector.is_connected() is True

        connector.shutdown()
        assert connector.is_connected() is False

    def test_is_connected_when_account_info_none(
        self, connected_connector: MT5Connector
    ) -> None:
        """❌ is_connected() returns False when account_info() is None."""
        # Arrange
        mt5_mock.configure(account_info=None)

        # Act / Assert
        assert connected_connector.is_connected() is False

    def test_is_healthy(self, connected_connector: MT5Connector) -> None:
        """✅ is_healthy() returns True for a fully connected connector."""
        # Arrange / Act
        healthy = connected_connector.is_healthy()

        # Assert
        assert healthy is True

    def test_is_healthy_unhealthy(
        self, connector: MT5Connector
    ) -> None:
        """❌ is_healthy() returns False when not connected."""
        # Arrange / Act
        healthy = connector.is_healthy()

        # Assert
        assert healthy is False

    # -- health_check ---------------------------------------------------

    def test_health_check(self, connected_connector: MT5Connector) -> None:
        """✅ health_check() returns a structured dict with healthy status."""
        # Arrange / Act
        result = connected_connector.health_check()

        # Assert
        assert isinstance(result, dict)
        assert result["status"] == "healthy"
        assert result["initialized"] is True
        assert result["connected"] is True
        assert result["server"] == "Exness"
        assert result["account"] == 12345678
        assert result["balance"] == 10000.0
        # Latency is optional — just check it's a key
        assert "latency_ms" in result

    def test_health_check_disconnected(self, connector: MT5Connector) -> None:
        """✅ health_check() returns disconnected state before init."""
        # Arrange / Act
        result = connector.health_check()

        # Assert
        assert result["status"] == "disconnected"
        assert result["initialized"] is False
        assert result["connected"] is False

    def test_health_check_degraded(self, connector: MT5Connector) -> None:
        """✅ health_check() returns degraded when init done but not logged in."""
        # Arrange
        connector.initialize()

        # Act
        result = connector.health_check()

        # Assert
        assert result["status"] == "degraded"
        assert result["initialized"] is True
        assert result["connected"] is False

    def test_health_check_terminal_info_none(
        self, connector: MT5Connector
    ) -> None:
        """✅ health_check() handles terminal_info returning None gracefully."""
        # Arrange
        mt5_mock.configure(terminal_info=None)
        connector.initialize()

        # Act
        result = connector.health_check()

        # Assert — should not raise; server stays None
        assert result["status"] == "degraded"
        assert result["initialized"] is True
        assert result["server"] is None

    # -- context manager ------------------------------------------------

    def test_context_manager(self, settings: MTSettings) -> None:
        """✅ Context manager connects on enter and shuts down on exit."""
        # Arrange
        auto_settings = settings.model_copy(
            update={"mt5_enable_auto_connection": True}
        )

        # Act
        with MT5Connector(auto_settings) as conn:
            # Assert inside context — connected
            assert conn.is_connected() is True

        # Assert after exit — shut down
        assert conn.is_initialized() is False
        assert conn.is_connected() is False
        assert conn._shutdown is True

    def test_context_manager_no_auto_connect(
        self, connector: MT5Connector
    ) -> None:
        """✅ Context manager does not auto-connect when setting is False."""
        # Act
        with connector as conn:
            # Assert — auto-connection is disabled in settings fixture
            assert conn.is_connected() is False

        # Assert — shutdown still runs
        assert conn._shutdown is True

    # -- singleton convenience API --------------------------------------

    def test_get_connector_singleton(self) -> None:
        """✅ get_connector() returns the same instance each time."""
        # Act
        a = get_connector()
        b = get_connector()

        # Assert
        assert a is b

    def test_close_connector(self) -> None:
        """✅ close_connector() shuts down and resets the singleton."""
        # Arrange
        conn = get_connector()
        conn.initialize()

        # Act
        close_connector()

        # Assert
        new_conn = get_connector()
        assert new_conn is not conn  # Fresh instance
        assert new_conn.is_initialized() is False

    def test_ensure_connected(self) -> None:
        """✅ ensure_connected() connects the global singleton."""
        # Act
        result = ensure_connected()

        # Assert
        assert result is True
        conn = get_connector()
        assert conn.is_connected() is True

    def test_ensure_connected_already_healthy(
        self,
    ) -> None:
        """✅ ensure_connected() returns True when already connected."""
        # Arrange — connect first
        ensure_connected()

        # Act
        result = ensure_connected()

        # Assert
        assert result is True

    # -- shutdown robustness --------------------------------------------

    def test_shutdown_handles_mt5_exception(
        self, connector: MT5Connector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ shutdown() catches and logs exceptions from mt5.shutdown()."""
        # Arrange
        connector.initialize()

        def _broken_shutdown() -> None:
            raise RuntimeError("MT5 crash")

        monkeypatch.setattr(mt5_mock, "shutdown", _broken_shutdown)

        # Act — should not propagate
        connector.shutdown()

        # Assert — state is still reset
        assert connector._shutdown is True
        assert connector.is_initialized() is False


# ═══════════════════════════════════════════════════════════════════════
# HealthMonitor & HealthStatus
# ═══════════════════════════════════════════════════════════════════════


class TestHealthStatus:
    """Data class serialisation / deserialisation."""

    def test_health_status_default(self) -> None:
        """✅ Default HealthStatus has disconnected status."""
        # Act
        status = HealthStatus()

        # Assert
        assert status.status == "disconnected"
        assert status.initialized is False
        assert status.connected is False
        assert status.server is None
        assert status.account is None
        assert status.balance is None

    def test_health_status_to_dict(self) -> None:
        """✅ to_dict() serialises all fields."""
        # Arrange
        status = HealthStatus(
            status="healthy",
            initialized=True,
            connected=True,
            server="Exness",
            account=12345,
            balance=5000.0,
            equity=5100.0,
            latency_ms=12.5,
            uptime_seconds=300.0,
            last_check=1000.0,
        )

        # Act
        d = status.to_dict()

        # Assert
        assert d["status"] == "healthy"
        assert d["account"] == 12345
        assert d["balance"] == 5000.0
        assert d["equity"] == 5100.0
        assert d["latency_ms"] == 12.5
        assert d["uptime_seconds"] == 300.0
        assert d["last_check"] == 1000.0

    def test_health_status_from_dict(self) -> None:
        """✅ from_dict() reconstructs a HealthStatus from a dict."""
        # Arrange
        data = {
            "status": "healthy",
            "initialized": True,
            "connected": True,
            "server": "Exness",
            "account": 12345,
            "balance": 5000.0,
            "equity": 5100.0,
            "latency_ms": 12.5,
            "uptime_seconds": 300.0,
            "last_check": 1000.0,
        }

        # Act
        status = HealthStatus.from_dict(data)

        # Assert
        assert isinstance(status, HealthStatus)
        assert status.status == "healthy"
        assert status.account == 12345
        assert status.balance == 5000.0
        assert status.equity == 5100.0

    def test_health_status_from_dict_ignores_extra_keys(self) -> None:
        """✅ from_dict() silently ignores unknown keys."""
        # Arrange
        data = {
            "status": "healthy",
            "initialized": True,
            "connected": True,
            "extra_unknown": "should be ignored",
        }

        # Act
        status = HealthStatus.from_dict(data)

        # Assert
        assert status.status == "healthy"
        assert not hasattr(status, "extra_unknown")

    def test_health_status_from_dict_none_values(self) -> None:
        """✅ from_dict() preserves optional None fields."""
        # Arrange
        data = {
            "status": "disconnected",
            "initialized": False,
            "connected": False,
            "server": None,
            "account": None,
            "balance": None,
        }

        # Act
        status = HealthStatus.from_dict(data)

        # Assert
        assert status.server is None
        assert status.account is None
        assert status.balance is None


class TestHealthMonitor:
    """HealthMonitor behaviour."""

    def test_health_monitor_check(
        self, connected_connector: MT5Connector
    ) -> None:
        """✅ check() returns healthy status for a connected connector."""
        # Arrange
        monitor = HealthMonitor(connected_connector)

        # Act
        status = monitor.check()

        # Assert
        assert status.status == "healthy"
        assert status.initialized is True
        assert status.connected is True
        assert status.balance == 10000.0
        assert status.account == 12345678
        assert status.server == "Exness"
        assert status.equity == 10000.0  # from mock account_info

    def test_health_monitor_check_disconnected(
        self, connector: MT5Connector
    ) -> None:
        """❌ check() returns disconnected when connector is not initialised."""
        # Arrange
        monitor = HealthMonitor(connector)

        # Act
        status = monitor.check()

        # Assert
        assert status.status == "disconnected"
        assert status.initialized is False
        assert status.connected is False
        assert status.uptime_seconds is None

    def test_health_monitor_check_degraded(
        self, connector: MT5Connector
    ) -> None:
        """✅ check() returns degraded when initialised but not logged in."""
        # Arrange
        connector.initialize()
        monitor = HealthMonitor(connector)

        # Act
        status = monitor.check()

        # Assert
        assert status.status == "degraded"
        assert status.initialized is True
        assert status.connected is False

    def test_health_monitor_uptime(
        self, connected_connector: MT5Connector
    ) -> None:
        """✅ uptime_seconds grows between consecutive checks."""
        # Arrange
        monitor = HealthMonitor(connected_connector)

        # Act
        status1 = monitor.check()
        status2 = monitor.check()

        # Assert
        assert status1.uptime_seconds is not None
        assert status2.uptime_seconds is not None
        assert status2.uptime_seconds >= status1.uptime_seconds

    def test_health_monitor_uptime_resets_on_disconnect(
        self, connected_connector: MT5Connector
    ) -> None:
        """✅ uptime resets when connection drops between checks."""
        # Arrange
        monitor = HealthMonitor(connected_connector)
        status1 = monitor.check()
        assert status1.uptime_seconds is not None

        # Disconnect by logging out the mock
        mt5_mock.configure(account_info=None, initialize=True)

        # Act
        status2 = monitor.check()

        # Assert
        assert status2.connected is False
        assert status2.uptime_seconds is None

    def test_health_monitor_is_healthy(
        self, connected_connector: MT5Connector
    ) -> None:
        """✅ is_healthy() returns True when last status was healthy."""
        # Arrange
        monitor = HealthMonitor(connected_connector)
        monitor.check()

        # Act / Assert
        assert monitor.is_healthy() is True

    def test_health_monitor_is_healthy_not_connected(
        self, connector: MT5Connector
    ) -> None:
        """❌ is_healthy() returns False when never checked or disconnected."""
        # Arrange
        monitor = HealthMonitor(connector)

        # Act / Assert — default last_status is disconnected
        assert monitor.is_healthy() is False

    def test_health_monitor_last_status(
        self, connector: MT5Connector
    ) -> None:
        """✅ last_status property returns the most recent check result."""
        # Arrange
        monitor = HealthMonitor(connector)
        assert monitor.last_status.status == "disconnected"

        # Act
        connector.initialize()
        connector.login()
        status = monitor.check()

        # Assert
        assert monitor.last_status is status
        assert monitor.last_status.status == "healthy"

    def test_health_monitor_check_handles_exception(
        self, connector: MT5Connector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ check() returns error status when connector.health_check raises."""
        # Arrange
        def _broken_health_check() -> dict[str, Any]:
            raise RuntimeError("Unexpected error")

        monkeypatch.setattr(connector, "health_check", _broken_health_check)
        monitor = HealthMonitor(connector)

        # Act
        status = monitor.check()

        # Assert
        assert status.status == "error"
        assert "Unexpected error" in (status.error or "")

    def test_health_monitor_fetch_equity_fails_silently(
        self, connected_connector: MT5Connector, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ _fetch_equity returning None does not break the health check."""
        # Arrange
        mt5_mock.configure(account_info=None)
        monitor = HealthMonitor(connected_connector)

        # Act
        status = monitor.check()

        # Assert — equity should be None, but status should not be error
        assert status.equity is None
        assert status.status != "error"


# ═══════════════════════════════════════════════════════════════════════
# Initializer
# ═══════════════════════════════════════════════════════════════════════


class TestInitializer:
    """detect_terminal_path and get_terminal_info."""

    def test_detect_terminal_path_non_windows(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ detect_terminal_path() returns None on an unknown OS (e.g. "Java")."""
        # Arrange
        monkeypatch.setattr("platform.system", lambda: "Java")

        # Act
        path = detect_terminal_path()

        # Assert
        assert path is None

    def test_get_terminal_info(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """✅ get_terminal_info() returns terminal data when MT5 is connected."""
        # Arrange
        mt5_mock.reset()
        mt5_mock.initialize()  # set up mock as initialized

        # Act
        info = get_terminal_info()

        # Assert
        assert info is not None
        assert isinstance(info, dict)
        assert info["name"] == "MetaTrader 5"
        assert info["company"] == "Exness"
        assert info["server"] == "Exness-MT5Trial"
        assert info["build"] == 4000
        assert info["trade_allowed"] is True
        assert info["connected"] is True

    def test_get_terminal_info_none_when_mt5_not_initialized(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ get_terminal_info() returns None when terminal_info() is None."""
        # Arrange
        mt5_mock.configure(terminal_info=None)

        # Act
        info = get_terminal_info()

        # Assert
        assert info is None

    def test_get_terminal_info_none_on_import_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ get_terminal_info() returns None when MetaTrader5 is absent."""
        # Arrange — temporarily remove the mock so the local import fails
        saved = sys.modules.pop("MetaTrader5")

        try:
            # Act
            info = get_terminal_info()
        finally:
            # Restore for other tests
            sys.modules["MetaTrader5"] = saved

        # Assert
        assert info is None


# ═══════════════════════════════════════════════════════════════════════
# Edge Cases
# ═══════════════════════════════════════════════════════════════════════


class TestEdgeCases:
    """Boundary conditions and unusual scenarios."""

    def test_mt5_not_installed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """❌ Methods raise ConnectionError when MetaTrader5 is unavailable."""
        # Arrange — patch the module-level flags in connector.py
        monkeypatch.setattr(_connector_mod, "_HAS_MT5", False)
        monkeypatch.setattr(_connector_mod, "mt5", None)

        connector = MT5Connector(
            MTSettings(
                mt5_account=12345678,
                mt5_password=SecretStr("pw"),
                mt5_server="Exness-MT5Trial",
                mt5_enable_auto_connection=False,
            )
        )

        # Act / Assert — each method that calls _ensure_mt5_available
        with pytest.raises(ConnectionError, match="MetaTrader5 package is not installed"):
            connector.initialize()

        with pytest.raises(ConnectionError, match="MetaTrader5 package is not installed"):
            connector.login()

        with pytest.raises(ConnectionError, match="MetaTrader5 package is not installed"):
            connector.shutdown()

        # is_initialized / is_connected / health_check degrade gracefully
        assert connector.is_initialized() is False
        assert connector.is_connected() is False
        hc = connector.health_check()
        assert hc["status"] == "disconnected"
        assert "not installed" in hc.get("error", "")

    def test_thread_safety_concurrent_initialize(
        self, settings: MTSettings
    ) -> None:
        """✅ Multiple threads can initialise the same connector safely."""
        # Arrange
        connector = MT5Connector(settings)
        results: list[bool] = []
        errors: list[Exception] = []
        lock = threading.Lock()

        def _worker() -> None:
            try:
                ok = connector.initialize()
                with lock:
                    results.append(ok)
            except Exception as e:
                with lock:
                    errors.append(e)

        threads = [threading.Thread(target=_worker) for _ in range(10)]

        # Act
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Assert
        assert len(errors) == 0, f"Unexpected errors: {errors}"
        assert any(results)  # At least one succeeded (first)
        assert connector.is_initialized() is True

    def test_thread_safety_concurrent_get_connector(
        self,
    ) -> None:
        """✅ get_connector() is safe to call from multiple threads."""
        # Arrange
        instances: list[MT5Connector] = []
        lock = threading.Lock()

        def _worker() -> None:
            conn = get_connector()
            with lock:
                instances.append(conn)

        threads = [threading.Thread(target=_worker) for _ in range(20)]

        # Act
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Assert — all threads got the same singleton
        assert len(instances) == 20
        first = instances[0]
        for inst in instances[1:]:
            assert inst is first

    def test_close_connector_is_idempotent(self) -> None:
        """✅ close_connector() can be called multiple times safely."""
        # Arrange
        conn = get_connector()
        conn.initialize()

        # Act
        close_connector()
        close_connector()  # second call

        # Assert — no error, singleton is refreshed
        new_conn = get_connector()
        assert new_conn is not conn

    def test_shutdown_when_not_initialized(self, connector: MT5Connector) -> None:
        """✅ shutdown() is safe even when never initialised."""
        # Act (should not raise)
        connector.shutdown()

        # Assert
        assert connector._shutdown is True

    def test_connect_after_shutdown(self, connector: MT5Connector) -> None:
        """✅ A shut-down connector can be re-connected."""
        # Arrange
        connector.initialize()
        connector.login()
        connector.shutdown()
        assert connector.is_connected() is False

        # Act
        ok = connector.connect()

        # Assert
        assert ok is True
        assert connector.is_connected() is True
