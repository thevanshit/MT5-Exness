"""Comprehensive pytest tests for the FastAPI REST API routes.

Covers health, market data, account info, trading operations, error
handling, and edge cases — with all MT5 interactions mocked via the
``tests.mocks.mt5_mock`` module patched into ``sys.modules['MetaTrader5']``.
"""

from __future__ import annotations

import os
import sys
from typing import Any

import pytest
from fastapi.testclient import TestClient

# ── Environment ──────────────────────────────────────────────────────
# Set required env vars BEFORE any settings-related import.
os.environ["MT5_ACCOUNT"] = "12345678"
os.environ["MT5_PASSWORD"] = "test_trader_pwd"
os.environ["MT5_SERVER"] = "Exness-MT5Trial"

# ── Mock patching ────────────────────────────────────────────────────
# Replace MetaTrader5 with the test double before any project module
# imports MetaTrader5.
import tests.mocks.mt5_mock as mt5_mock  # noqa: E402

sys.modules["MetaTrader5"] = mt5_mock

# Now it is safe to import the FastAPI application factory.
from mt5_exness.api.app import create_app  # noqa: E402


# ═══════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════

@pytest.fixture(autouse=True)
def reset_mock() -> None:
    """Reset the MT5 mock state before every test.

    Clears custom return values, simulated errors, and mutable
    collections (positions, orders, history) so that each test
    starts from a clean default state.
    """
    mt5_mock.reset()
    yield


@pytest.fixture
def client() -> TestClient:
    """Create a TestClient connected to a fresh API app instance.

    The lifespan handler auto-connects to MT5 (which uses the mock).
    By default the mock reports a healthy connection.
    """
    app = create_app()
    with TestClient(app) as c:
        yield c


def _add_position(
    ticket: int = 1,
    symbol: str = "EURUSD",
    volume: float = 0.1,
    pos_type: int = 0,  # 0 = buy
    price_open: float = 1.10500,
    sl: float = 0.0,
    tp: float = 0.0,
    profit: float = 0.0,
    **overrides: Any,
) -> None:
    """Add a Position named-tuple to the mock's state."""
    mt5_mock._state.positions.append(
        mt5_mock.Position(
            ticket=ticket,
            symbol=symbol,
            magic=0,
            identifier=ticket,
            time=1_000_000,
            time_msc=1_000_000_000,
            time_update=1_000_000,
            time_update_msc=1_000_000_000,
            type=pos_type,
            volume=volume,
            price_open=price_open,
            sl=sl,
            tp=tp,
            price_current=price_open + 0.0010,
            commission=0.0,
            swap=0.0,
            profit=profit,
            comment="",
            external_id="",
            **{k: v for k, v in overrides.items() if k in mt5_mock.Position._fields},
        )
    )


def _add_order(
    ticket: int = 1,
    symbol: str = "EURUSD",
    volume: float = 0.1,
    order_type: int = 2,  # 2 = buy_limit
    price_open: float = 1.10000,
    sl: float = 0.0,
    tp: float = 0.0,
    **overrides: Any,
) -> None:
    """Add an Order named-tuple to the mock's state."""
    mt5_mock._state.orders.append(
        mt5_mock.Order(
            ticket=ticket,
            symbol=symbol,
            magic=0,
            identifier=ticket,
            time_setup=1_000_000,
            time_setup_msc=1_000_000_000,
            time_done=0,
            time_done_msc=0,
            time_expiration=0,
            type=order_type,
            state=1,
            volume_initial=volume,
            volume_current=volume,
            price_open=price_open,
            sl=sl,
            tp=tp,
            price_stop_limit=0.0,
            commission=0.0,
            swap=0.0,
            profit=0.0,
            comment="",
            external_id="",
            **{k: v for k, v in overrides.items() if k in mt5_mock.Order._fields},
        )
    )


# ═══════════════════════════════════════════════════════════════════════
# Health Routes
# ═══════════════════════════════════════════════════════════════════════

class TestHealthRoutes:
    """Health-check endpoint coverage."""

    def test_health_check(self, client: TestClient) -> None:
        """✅ GET /health returns 200 with expected status fields."""
        resp = client.get("/health")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "meta" in body
        assert "status" in body["data"]
        assert "initialized" in body["data"]
        assert "connected" in body["data"]
        assert "timestamp" in body["data"]
        assert body["data"]["status"] in ("healthy", "degraded", "disconnected")

    def test_health_check_connected(self, client: TestClient) -> None:
        """✅ GET /health returns account and balance when connected."""
        resp = client.get("/health")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["status"] == "healthy"
        assert body["data"]["connected"] is True
        assert body["data"]["initialized"] is True
        assert body["data"]["account"] is not None
        assert body["data"]["balance"] is not None

    def test_health_check_disconnected(self) -> None:
        """❌ GET /health reports 'disconnected' when MT5 init fails."""
        mt5_mock.configure(initialize=False)

        app = create_app()
        with TestClient(app) as c:
            resp = c.get("/health")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["status"] == "disconnected"
        assert body["data"]["connected"] is False
        assert body["data"]["initialized"] is False

    def test_health_check_degraded(self) -> None:
        """❌ GET /health reports 'degraded' when initialized but not logged in."""
        mt5_mock.configure(account_info=None)

        app = create_app()
        with TestClient(app) as c:
            resp = c.get("/health")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["status"] == "degraded"
        assert body["data"]["initialized"] is True
        assert body["data"]["connected"] is False


# ═══════════════════════════════════════════════════════════════════════
# Market Routes
# ═══════════════════════════════════════════════════════════════════════

class TestMarketRoutes:
    """Market-data endpoint coverage (symbols, rates, ticks)."""

    def test_list_symbols(self, client: TestClient) -> None:
        """✅ GET /market/symbols returns 200 with a data array."""
        resp = client.get("/market/symbols")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert len(body["data"]) > 0

    def test_list_symbols_count(self, client: TestClient) -> None:
        """✅ meta.count matches the length of data."""
        resp = client.get("/market/symbols")

        assert resp.status_code == 200
        body = resp.json()
        assert body["meta"]["count"] == len(body["data"])

    def test_watchlist_symbols(self, client: TestClient) -> None:
        """✅ GET /market/symbols/watchlist returns watchlist symbols."""
        resp = client.get("/market/symbols/watchlist")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert "meta" in body

    def test_symbol_info(self, client: TestClient) -> None:
        """✅ GET /market/symbols/EURUSD returns 200 with symbol info."""
        resp = client.get("/market/symbols/EURUSD")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["name"] == "EURUSD"
        assert "bid" in body["data"]
        assert "ask" in body["data"]
        assert "digits" in body["data"]

    def test_symbol_info_not_found(self, client: TestClient) -> None:
        """❌ GET /market/symbols/INVALID returns 404."""
        resp = client.get("/market/symbols/INVALID")

        assert resp.status_code == 404
        body = resp.json()
        assert "detail" in body
        # FastAPI 422 / custom 404 detail shape
        detail = body.get("detail", body)
        if isinstance(detail, dict):
            assert "code" in detail or "message" in detail

    def test_rates(self, client: TestClient) -> None:
        """✅ GET /market/rates/EURUSD?timeframe=H1&count=10 returns data."""
        resp = client.get("/market/rates/EURUSD", params={"timeframe": "H1", "count": 10})

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert len(body["data"]) == 10
        assert body["meta"]["symbol"] == "EURUSD"

    def test_rates_invalid_timeframe(self, client: TestClient) -> None:
        """❌ GET /market/rates/EURUSD?timeframe=INVALID returns 400."""
        resp = client.get("/market/rates/EURUSD", params={"timeframe": "INVALID"})

        assert resp.status_code == 400
        body = resp.json()
        detail = body.get("detail", body)
        if isinstance(detail, dict):
            assert detail.get("code") == "INVALID_TIMEFRAME" or "INVALID" in str(detail)

    def test_rates_with_path_timeframe(self, client: TestClient) -> None:
        """✅ GET /market/rates/EURUSD/H1 returns rate data."""
        resp = client.get("/market/rates/EURUSD/H1", params={"count": 5})

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert len(body["data"]) > 0
        assert body["meta"]["timeframe"] == "H1"

    def test_tick(self, client: TestClient) -> None:
        """✅ GET /market/tick/EURUSD returns tick data."""
        resp = client.get("/market/tick/EURUSD")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "bid" in body["data"]
        assert "ask" in body["data"]
        assert "time" in body["data"]

    def test_tick_not_found(self, client: TestClient) -> None:
        """❌ GET /market/tick/INVALID returns 404 when mock returns None."""
        mt5_mock.configure(symbol_info_tick=None)

        resp = client.get("/market/tick/INVALID")

        assert resp.status_code == 404

    def test_ticks(self, client: TestClient) -> None:
        """✅ GET /market/ticks/EURUSD returns tick array."""
        resp = client.get("/market/ticks/EURUSD")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert len(body["data"]) > 0
        assert "meta" in body
        assert body["meta"]["symbol"] == "EURUSD"


# ═══════════════════════════════════════════════════════════════════════
# Account Routes
# ═══════════════════════════════════════════════════════════════════════

class TestAccountRoutes:
    """Account information endpoint coverage."""

    def test_account_info(self, client: TestClient) -> None:
        """✅ GET /account returns account info with balance, equity, leverage."""
        resp = client.get("/account")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert body["data"]["balance"] == 10000.0
        assert body["data"]["equity"] == 10000.0
        assert body["data"]["leverage"] == 100
        assert "login" in body["data"]
        assert "currency" in body["data"]

    def test_account_risk(self, client: TestClient) -> None:
        """✅ GET /account/risk returns risk metrics."""
        resp = client.get("/account/risk")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        data = body["data"]
        assert "balance" in data
        assert "equity" in data
        assert "margin" in data
        assert "free_margin" in data
        assert "margin_level" in data
        assert "open_positions" in data
        assert "leverage" in data

    def test_positions_empty(self, client: TestClient) -> None:
        """✅ GET /account/positions returns empty list initially."""
        resp = client.get("/account/positions")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"] == []
        assert body["meta"]["count"] == 0

    def test_positions_with_mock_data(self, client: TestClient) -> None:
        """✅ GET /account/positions returns added positions."""
        _add_position(ticket=1, symbol="EURUSD", volume=0.5, pos_type=0)
        _add_position(ticket=2, symbol="GBPUSD", volume=0.3, pos_type=1)

        resp = client.get("/account/positions")

        assert resp.status_code == 200
        body = resp.json()
        assert len(body["data"]) == 2
        assert body["meta"]["count"] == 2
        tickets = {p["ticket"] for p in body["data"]}
        assert tickets == {1, 2}

    def test_position_by_ticket(self, client: TestClient) -> None:
        """✅ GET /account/positions/1 returns specific position."""
        _add_position(ticket=1, symbol="EURUSD", volume=0.5, price_open=1.10500)

        resp = client.get("/account/positions/1")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["ticket"] == 1
        assert body["data"]["symbol"] == "EURUSD"
        assert body["data"]["volume"] == 0.5

    def test_position_by_ticket_not_found(self, client: TestClient) -> None:
        """❌ GET /account/positions/99999 returns 404."""
        resp = client.get("/account/positions/99999")

        assert resp.status_code == 404

    def test_orders_empty(self, client: TestClient) -> None:
        """✅ GET /account/orders returns empty list initially."""
        resp = client.get("/account/orders")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"] == []
        assert body["meta"]["count"] == 0

    def test_orders_with_mock_data(self, client: TestClient) -> None:
        """✅ GET /account/orders returns added pending orders."""
        _add_order(ticket=10, symbol="EURUSD", volume=0.2, order_type=2, price_open=1.09000)
        _add_order(ticket=11, symbol="GBPUSD", volume=0.1, order_type=3, price_open=1.27000)

        resp = client.get("/account/orders")

        assert resp.status_code == 200
        body = resp.json()
        assert len(body["data"]) == 2
        assert body["meta"]["count"] == 2

    def test_order_by_ticket(self, client: TestClient) -> None:
        """✅ GET /account/orders/1 returns specific order."""
        _add_order(ticket=1, symbol="EURUSD", volume=0.2, order_type=2, price_open=1.09000)

        resp = client.get("/account/orders/1")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["ticket"] == 1
        assert body["data"]["symbol"] == "EURUSD"

    def test_order_by_ticket_not_found(self, client: TestClient) -> None:
        """❌ GET /account/orders/99999 returns 404."""
        resp = client.get("/account/orders/99999")

        assert resp.status_code == 404

    def test_history(self, client: TestClient) -> None:
        """✅ GET /account/history?days=7 returns history data."""
        resp = client.get("/account/history", params={"days": 7})

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert "meta" in body
        assert body["meta"]["days"] == 7

    def test_orders_history(self, client: TestClient) -> None:
        """✅ GET /account/orders-history returns order history."""
        resp = client.get("/account/orders-history", params={"days": 7})

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert "meta" in body


# ═══════════════════════════════════════════════════════════════════════
# Trading Routes
# ═══════════════════════════════════════════════════════════════════════

class TestTradingRoutes:
    """Trading operation endpoint coverage."""

    MARKET_ORDER_BODY: dict[str, Any] = {
        "symbol": "EURUSD",
        "volume": 0.1,
        "side": "buy",
    }

    PENDING_ORDER_BODY: dict[str, Any] = {
        "symbol": "EURUSD",
        "volume": 0.1,
        "side": "buy",
        "order_type": "buy_limit",
        "price": 1.09000,
    }

    def test_market_order(self, client: TestClient) -> None:
        """✅ POST /trade/orders/market returns 200 with ticket."""
        resp = client.post("/trade/orders/market", json=self.MARKET_ORDER_BODY)

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "ticket" in body["data"]
        assert body["data"]["success"] is True
        assert body["meta"]["operation"] == "market_order"

    def test_market_order_invalid_side(self, client: TestClient) -> None:
        """❌ POST /trade/orders/market with bad side returns 422 (Pydantic validation)."""
        body = {**self.MARKET_ORDER_BODY, "side": "invalid"}
        resp = client.post("/trade/orders/market", json=body)

        # FastAPI's Pydantic validation rejects invalid pattern with 422.
        assert resp.status_code == 422

    def test_market_order_invalid_volume(self, client: TestClient) -> None:
        """❌ POST /trade/orders/market with volume=0 returns 422 (Pydantic gt constraint)."""
        body = {**self.MARKET_ORDER_BODY, "volume": 0}
        resp = client.post("/trade/orders/market", json=body)

        assert resp.status_code == 422

    def test_pending_order(self, client: TestClient) -> None:
        """✅ POST /trade/orders/pending returns 200 with ticket."""
        resp = client.post("/trade/orders/pending", json=self.PENDING_ORDER_BODY)

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert "ticket" in body["data"]
        assert body["data"]["success"] is True
        assert body["meta"]["operation"] == "pending_order"

    def test_pending_order_invalid_type(self, client: TestClient) -> None:
        """❌ POST /trade/orders/pending with bad order_type returns 422 (Pydantic regex)."""
        body = {**self.PENDING_ORDER_BODY, "order_type": "invalid_type"}
        resp = client.post("/trade/orders/pending", json=body)

        assert resp.status_code == 422

    def test_modify_position(self, client: TestClient) -> None:
        """✅ POST /trade/positions/1/modify with sl/tp returns success."""
        _add_position(ticket=1, symbol="EURUSD", volume=0.5)

        resp = client.post(
            "/trade/positions/1/modify",
            json={"sl": 1.09000, "tp": 1.12000},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["success"] is True
        assert body["meta"]["operation"] == "modify_position"
        assert body["meta"]["ticket"] == 1

    def test_modify_position_not_found(self, client: TestClient) -> None:
        """❌ POST /trade/positions/99999/modify returns 422."""
        resp = client.post(
            "/trade/positions/99999/modify",
            json={"sl": 1.09000, "tp": 1.12000},
        )

        assert resp.status_code == 422

    def test_cancel_order(self, client: TestClient) -> None:
        """✅ POST /trade/orders/1/cancel returns success."""
        _add_order(ticket=1, symbol="EURUSD", volume=0.2, order_type=2, price_open=1.09000)

        resp = client.post("/trade/orders/1/cancel")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["success"] is True
        assert body["meta"]["operation"] == "cancel_order"

    def test_close_position(self, client: TestClient) -> None:
        """✅ POST /trade/positions/1/close returns success."""
        _add_position(ticket=1, symbol="EURUSD", volume=0.5, pos_type=0)

        resp = client.post("/trade/positions/1/close")

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"]["success"] is True
        assert body["meta"]["operation"] == "close_position"
        assert body["meta"]["ticket"] == 1

    def test_close_all_positions(self, client: TestClient) -> None:
        """✅ POST /trade/positions/close-all closes all open positions."""
        _add_position(ticket=1, symbol="EURUSD", volume=0.5)
        _add_position(ticket=2, symbol="GBPUSD", volume=0.3)

        resp = client.post("/trade/positions/close-all")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert body["meta"]["operation"] == "close_all"
        assert len(body["data"]) == 2

    def test_close_symbol_positions(self, client: TestClient) -> None:
        """✅ POST /trade/positions/close-symbol/EURUSD closes positions for symbol."""
        _add_position(ticket=1, symbol="EURUSD", volume=0.5)
        _add_position(ticket=2, symbol="GBPUSD", volume=0.3)

        resp = client.post("/trade/positions/close-symbol/EURUSD")

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert isinstance(body["data"], list)
        assert body["meta"]["operation"] == "close_EURUSD"

    def test_calculate_size(self, client: TestClient) -> None:
        """✅ POST /trade/calculate-size returns position_size."""
        resp = client.post(
            "/trade/calculate-size",
            json={"symbol": "EURUSD", "risk_percent": 2.0, "stop_loss_points": 50},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert "data" in body
        assert body["data"]["symbol"] == "EURUSD"
        assert "position_size" in body["data"]
        assert isinstance(body["data"]["position_size"], float)
        assert body["data"]["position_size"] > 0

    # ── Negative trading tests ───────────────────────────────────────

    def test_close_position_not_found(self, client: TestClient) -> None:
        """❌ POST /trade/positions/99999/close returns 422."""
        resp = client.post("/trade/positions/99999/close")

        assert resp.status_code == 422

    def test_cancel_order_not_found(self, client: TestClient) -> None:
        """❌ POST /trade/orders/99999/cancel returns 422."""
        resp = client.post("/trade/orders/99999/cancel")

        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════════════
# Error Handling
# ═══════════════════════════════════════════════════════════════════════

class TestErrorHandling:
    """API error-handling coverage."""

    def test_404_handler(self, client: TestClient) -> None:
        """❌ Unknown route returns 404."""
        resp = client.get("/nonexistent/route")

        assert resp.status_code == 404

    def test_404_handler_post(self, client: TestClient) -> None:
        """❌ Unknown POST route returns 404."""
        resp = client.post("/nonexistent/route")

        assert resp.status_code == 404

    def test_api_error_format(self, client: TestClient) -> None:
        """❌ Error responses contain code, message, and optional details.

        Hit a route that returns a known 400 to inspect the error shape.
        """
        resp = client.get("/market/rates/EURUSD", params={"timeframe": "BOGUS"})
        assert resp.status_code == 400

        body = resp.json()
        # FastAPI with HTTPException(detail=dict) embeds it under "detail".
        detail = body.get("detail", body)
        assert isinstance(detail, dict)
        # Domain errors carry "code" and "message" keys.
        assert "code" in detail or "message" in detail

    def test_market_data_error_503(self, client: TestClient) -> None:
        """❌ Market data errors propagate as 503."""
        mt5_mock.configure(symbols_get=None)

        resp = client.get("/market/symbols")

        assert resp.status_code == 503
        body = resp.json()
        detail = body.get("detail", body)
        if isinstance(detail, dict):
            assert "code" in detail or "message" in detail


# ═══════════════════════════════════════════════════════════════════════
# Edge Cases
# ═══════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Boundary conditions and unusual states."""

    def test_missing_body_422(self, client: TestClient) -> None:
        """❌ POST /trade/orders/market without body returns 422."""
        resp = client.post("/trade/orders/market", json={})

        assert resp.status_code == 422

    def test_partial_body_422(self, client: TestClient) -> None:
        """❌ POST /trade/orders/market with missing required field returns 422."""
        resp = client.post("/trade/orders/market", json={"symbol": "EURUSD"})

        assert resp.status_code == 422

    def test_trading_not_connected(self) -> None:
        """❌ Trading endpoint returns error when MT5 is not connected.

        Configure the mock so initialisation *and* account info fail,
        then verify the market-order endpoint returns a 4xx error.
        """
        mt5_mock.configure(initialize=False)

        app = create_app()
        with TestClient(app) as c:
            resp = c.post(
                "/trade/orders/market",
                json={"symbol": "EURUSD", "volume": 0.1, "side": "buy"},
            )

        # Without MT5 connection the service cannot validate the symbol /
        # check margin, so it returns a 4xx client error.
        assert resp.status_code in (400, 422, 503)

    def test_history_empty(self, client: TestClient) -> None:
        """✅ GET /account/history returns empty list when no deals exist."""
        resp = client.get("/account/history", params={"days": 7})

        assert resp.status_code == 200
        body = resp.json()
        assert body["data"] == []
        assert body["meta"]["count"] == 0

    def test_positions_empty(self, client: TestClient) -> None:
        """✅ GET /account/positions returns empty list when none open."""
        resp = client.get("/account/positions")

        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_rates_zero_count(self, client: TestClient) -> None:
        """❌ GET /market/rates/EURUSD?count=0 returns 422 (min ge=1)."""
        resp = client.get("/market/rates/EURUSD", params={"count": 0})

        assert resp.status_code == 422

    def test_rates_excessive_count(self, client: TestClient) -> None:
        """❌ GET /market/rates/EURUSD?count=2000 returns 422 (max le=1000)."""
        resp = client.get("/market/rates/EURUSD", params={"count": 2000})

        assert resp.status_code == 422

    def test_symbol_info_with_suffix(self, client: TestClient) -> None:
        """✅ GET /market/symbols/EURUSD.m returns symbol info (suffix handling)."""
        resp = client.get("/market/symbols/EURUSD.m")

        assert resp.status_code == 200
        body = resp.json()
        # The mock returns EURUSD data for any symbol that starts with EURUSD.
        assert "data" in body
        assert "name" in body["data"]
