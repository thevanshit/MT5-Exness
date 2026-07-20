"""Comprehensive pytest tests for the ``mt5_exness.account`` module.

Covers account info, positions, orders, and history retrieval with
positive tests (success paths) and negative tests (failure/edge cases).
"""

# ruff: noqa: E402 — imports after sys.modules patching required for mock

from __future__ import annotations

import sys
import time
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

import tests.mocks.mt5_mock as mt5_mock

sys.modules["MetaTrader5"] = mt5_mock

from mt5_exness.account.history import get_history, get_orders_history  # noqa: E402
from mt5_exness.account.info import get_account_info  # noqa: E402
from mt5_exness.account.orders import get_order, get_orders  # noqa: E402
from mt5_exness.account.positions import get_position, get_positions  # noqa: E402
from mt5_exness.exceptions import ConnectionError  # noqa: E402

# ═══════════════════════════════════════════════════════════════════════
# Test Data Helpers
# ═══════════════════════════════════════════════════════════════════════


def _make_account_info(**kwargs) -> mt5_mock.AccountInfo:
    """Create an ``AccountInfo`` named tuple with overridable defaults."""
    defaults = dict(
        login=12345678,
        name="Test Trader",
        server="Exness-MT5Trial",
        currency="USD",
        company="Exness",
        balance=10000.0,
        equity=10000.0,
        margin=0.0,
        margin_free=10000.0,
        margin_level=0.0,
        margin_so_call=50.0,
        margin_so_so=30.0,
        margin_mode=2,
        trade_mode=0,
        leverage=100,
        limit_orders=200,
        profit=0.0,
        credit=0.0,
        fifo_close=False,
    )
    defaults.update(kwargs)
    return mt5_mock.AccountInfo(**defaults)


def _make_position(**kwargs) -> mt5_mock.Position:
    """Create a ``Position`` named tuple with overridable defaults."""
    now = int(time.time())
    defaults = dict(
        ticket=550000001,
        symbol="EURUSD",
        magic=0,
        identifier=0,
        time=now,
        time_msc=now * 1000,
        time_update=now,
        time_update_msc=now * 1000,
        type=0,
        volume=0.1,
        price_open=1.10500,
        sl=0.0,
        tp=0.0,
        price_current=1.10550,
        commission=-5.0,
        swap=0.0,
        profit=25.0,
        comment="Test position",
        external_id="",
    )
    defaults.update(kwargs)
    return mt5_mock.Position(**defaults)


def _make_order(**kwargs) -> mt5_mock.Order:
    """Create an ``Order`` named tuple with overridable defaults."""
    now = int(time.time())
    defaults = dict(
        ticket=550000002,
        symbol="EURUSD",
        magic=0,
        identifier=0,
        time_setup=now,
        time_setup_msc=now * 1000,
        time_done=0,
        time_done_msc=0,
        time_expiration=0,
        type=2,
        state=0,
        volume_initial=0.1,
        volume_current=0.1,
        price_open=1.10000,
        sl=0.0,
        tp=0.0,
        price_stop_limit=0.0,
        commission=0.0,
        swap=0.0,
        profit=0.0,
        comment="Test order",
        external_id="",
    )
    defaults.update(kwargs)
    return mt5_mock.Order(**defaults)


def _make_deal(**kwargs) -> mt5_mock.Deal:
    """Create a ``Deal`` named tuple with overridable defaults."""
    now = int(time.time())
    defaults = dict(
        ticket=500000001,
        order=550000001,
        symbol="EURUSD",
        magic=0,
        type=0,
        entry=0,
        reason=0,
        time=now,
        time_msc=now * 1000,
        volume=0.1,
        price=1.10500,
        commission=-5.0,
        swap=0.0,
        profit=25.0,
        fee=0.0,
        comment="Test deal",
        external_id="",
    )
    defaults.update(kwargs)
    return mt5_mock.Deal(**defaults)


# ═══════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════


@pytest.fixture(autouse=True)
def _reset_mock() -> None:
    """Reset the MT5 mock state before every test."""
    mt5_mock.reset()


@pytest.fixture
def mock_settings() -> MagicMock:
    """Patch ``get_settings`` to return controlled suffix lists."""
    settings = MagicMock()
    settings.symbols_suffixes = ["", ".m", ".c", ".z", ".r"]
    with patch("mt5_exness.config.get_settings", return_value=settings):
        yield settings


# ═══════════════════════════════════════════════════════════════════════
# Account Info Tests
# ═══════════════════════════════════════════════════════════════════════


class TestAccountInfo:
    """Tests for ``mt5_exness.account.info.get_account_info``."""

    # ── Positive: expected keys present ──────────────────────────────

    def test_get_account_info(self) -> None:
        """✅ Returns a dict with all expected account info keys."""
        result = get_account_info()

        expected_keys = {
            "login",
            "name",
            "server",
            "currency",
            "company",
            "balance",
            "equity",
            "margin",
            "margin_free",
            "margin_level",
            "margin_so_call",
            "margin_so_so",
            "margin_mode",
            "trade_mode",
            "leverage",
            "limit_orders",
            "profit",
            "credit",
            "fifo_close",
        }
        assert isinstance(result, dict)
        assert result.keys() == expected_keys

    # ── Positive: default values match mock defaults ─────────────────

    def test_get_account_info_values(self) -> None:
        """✅ Values match the mock's default account info."""
        result = get_account_info()

        assert result["login"] == 12345678
        assert result["name"] == "Test Trader"
        assert result["server"] == "Exness-MT5Trial"
        assert result["currency"] == "USD"
        assert result["balance"] == 10000.0
        assert result["equity"] == 10000.0
        assert result["margin"] == 0.0
        assert result["margin_free"] == 10000.0
        assert result["leverage"] == 100

    # ── Negative: not connected raises ConnectionError ───────────────

    def test_get_account_info_not_connected(self) -> None:
        """❌ Raises ``ConnectionError`` when ``account_info`` returns ``None``."""
        mt5_mock._state.logged_in = False

        with pytest.raises(ConnectionError) as exc_info:
            get_account_info()

        assert "Not connected" in str(exc_info.value)

    # ── Positive: profit field is present and numeric ────────────────

    def test_get_account_info_profit(self) -> None:
        """✅ ``profit`` field is present and a float."""
        mt5_mock.configure(account_info=_make_account_info(profit=150.75))

        result = get_account_info()

        assert "profit" in result
        assert isinstance(result["profit"], float)
        assert result["profit"] == 150.75

    # ── Positive: margin_level passes through correctly ──────────────

    def test_get_account_info_margin_level(self) -> None:
        """✅ ``margin_level`` passes through from MT5 correctly."""
        mt5_mock.configure(account_info=_make_account_info(
            margin=1000.0,
            equity=15000.0,
            margin_level=1500.0,
        ))

        result = get_account_info()

        assert result["margin_level"] == 1500.0
        assert result["margin"] == 1000.0
        assert result["equity"] == 15000.0

    # ── Edge case: zero margin returns margin_level 0.0 ──────────────

    def test_get_account_info_zero_margin(self) -> None:
        """✅ Zero margin with zero margin_level produces 0.0."""
        # The default mock already has margin=0.0, margin_level=0.0
        result = get_account_info()

        assert result["margin"] == 0.0
        assert result["margin_level"] == 0.0


# ═══════════════════════════════════════════════════════════════════════
# Positions Tests
# ═══════════════════════════════════════════════════════════════════════


class TestPositions:
    """Tests for ``get_positions`` and ``get_position``."""

    # ── Positive: empty list when no positions exist ─────────────────

    def test_get_positions_empty(self) -> None:
        """✅ No open positions returns an empty list."""
        result = get_positions()
        assert result == []

    # ── Positive: returns list of position dicts ─────────────────────

    def test_get_positions_with_data(self) -> None:
        """✅ Returns a list of position dicts when positions exist."""
        pos1 = _make_position(ticket=550000001, symbol="EURUSD", profit=25.0)
        pos2 = _make_position(ticket=550000002, symbol="GBPUSD", profit=-10.0)
        mt5_mock._state.positions.extend([pos1, pos2])

        result = get_positions()

        assert len(result) == 2
        assert result[0]["ticket"] == 550000001
        assert result[1]["ticket"] == 550000002

    # ── Positive: filter by symbol ───────────────────────────────────

    def test_get_positions_with_symbol(self) -> None:
        """✅ Filters positions by symbol."""
        pos1 = _make_position(ticket=550000001, symbol="EURUSD")
        pos2 = _make_position(ticket=550000002, symbol="GBPUSD")
        mt5_mock._state.positions.extend([pos1, pos2])

        result = get_positions(symbol="EURUSD")

        assert len(result) == 1
        assert result[0]["ticket"] == 550000001
        assert result[0]["symbol"] == "EURUSD"

    # ── Positive: symbol suffix fallback ─────────────────────────────

    def test_get_positions_with_symbol_suffix(self, mock_settings: MagicMock) -> None:
        """✅ Tries Exness suffixes when base symbol returns no positions."""
        pos = _make_position(symbol="EURUSD.m", ticket=550000001, profit=25.0)

        with patch("mt5_exness.account.positions.mt5.positions_get") as mock_pos_get:
            mock_pos_get.side_effect = [None, (pos,)]
            result = get_positions("EURUSD")

        assert len(result) == 1
        assert result[0]["symbol"] == "EURUSD.m"
        assert result[0]["ticket"] == 550000001

    # ── Positive: all required fields present in position dict ───────

    def test_get_positions_fields(self) -> None:
        """✅ Position dict contains all required keys."""
        pos = _make_position(ticket=550000001, symbol="EURUSD", profit=25.0)
        mt5_mock._state.positions.append(pos)

        result = get_positions()
        assert len(result) == 1
        d = result[0]

        required_keys = {
            "ticket", "symbol", "type", "type_str", "volume",
            "price_open", "price_current", "sl", "tp",
            "profit", "comment",
        }
        assert required_keys.issubset(d.keys())
        assert d["ticket"] == 550000001
        assert d["symbol"] == "EURUSD"
        assert d["profit"] == 25.0

    # ── Positive: type_str mapping ───────────────────────────────────

    def test_get_positions_type_str(self) -> None:
        """✅ Type 0 = \"buy\", type 1 = \"sell\"."""
        buy_pos = _make_position(ticket=550000001, type=0)
        sell_pos = _make_position(ticket=550000002, type=1)
        mt5_mock._state.positions.extend([buy_pos, sell_pos])

        result = get_positions()
        result.sort(key=lambda p: p["ticket"])

        assert result[0]["type"] == 0
        assert result[0]["type_str"] == "buy"
        assert result[1]["type"] == 1
        assert result[1]["type_str"] == "sell"

    # ── Positive: get_position by ticket ─────────────────────────────

    def test_get_position_by_ticket(self) -> None:
        """✅ Returns a position dict for a valid ticket."""
        pos = _make_position(ticket=550000001, symbol="EURUSD", profit=25.0)
        mt5_mock._state.positions.append(pos)

        result = get_position(ticket=550000001)

        assert isinstance(result, dict)
        assert result["ticket"] == 550000001
        assert result["symbol"] == "EURUSD"

    # ── Negative: get_position for non-existent ticket ───────────────

    def test_get_position_not_found(self) -> None:
        """❌ Returns ``None`` when ticket does not exist."""
        result = get_position(ticket=999999999)
        assert result is None

    # ── Positive: get_position field verification ────────────────────

    def test_get_position_fields(self) -> None:
        """✅ Verify ticket, symbol, and profit in returned dict."""
        pos = _make_position(ticket=550000001, symbol="XAUUSD", profit=125.50)
        mt5_mock._state.positions.append(pos)

        result = get_position(ticket=550000001)

        assert result is not None
        assert result["ticket"] == 550000001
        assert result["symbol"] == "XAUUSD"
        assert result["profit"] == 125.50

    # ── Edge case: position with zero profit ─────────────────────────

    def test_get_position_zero_profit(self) -> None:
        """✅ A position with zero profit returns profit=0.0."""
        pos = _make_position(ticket=550000001, profit=0.0)
        mt5_mock._state.positions.append(pos)

        result = get_position(ticket=550000001)

        assert result is not None
        assert result["profit"] == 0.0


# ═══════════════════════════════════════════════════════════════════════
# Orders Tests
# ═══════════════════════════════════════════════════════════════════════


class TestOrders:
    """Tests for ``get_orders`` and ``get_order``."""

    # ── Positive: empty list when no orders exist ────────────────────

    def test_get_orders_empty(self) -> None:
        """✅ No pending orders returns an empty list."""
        result = get_orders()
        assert result == []

    # ── Positive: returns list of order dicts ────────────────────────

    def test_get_orders_with_data(self) -> None:
        """✅ Returns a list of order dicts when orders exist."""
        ord1 = _make_order(ticket=550000002, symbol="EURUSD", type=2)
        ord2 = _make_order(ticket=550000003, symbol="GBPUSD", type=3)
        mt5_mock._state.orders.extend([ord1, ord2])

        result = get_orders()

        assert len(result) == 2
        assert result[0]["ticket"] == 550000002
        assert result[1]["ticket"] == 550000003

    # ── Positive: filter by symbol ───────────────────────────────────

    def test_get_orders_with_symbol(self) -> None:
        """✅ Filters orders by symbol."""
        ord1 = _make_order(ticket=550000002, symbol="EURUSD")
        ord2 = _make_order(ticket=550000003, symbol="GBPUSD")
        mt5_mock._state.orders.extend([ord1, ord2])

        result = get_orders(symbol="EURUSD")

        assert len(result) == 1
        assert result[0]["ticket"] == 550000002

    # ── Positive: symbol suffix fallback for orders ──────────────────

    def test_get_orders_with_symbol_suffix(self, mock_settings: MagicMock) -> None:
        """✅ Tries Exness suffixes when base symbol returns no orders."""
        order = _make_order(symbol="EURUSD.m", ticket=550000002, type=2)

        with patch("mt5_exness.account.orders.mt5.orders_get") as mock_ord_get:
            mock_ord_get.side_effect = [None, (order,)]
            result = get_orders("EURUSD")

        assert len(result) == 1
        assert result[0]["symbol"] == "EURUSD.m"

    # ── Positive: all required fields in order dict ──────────────────

    def test_get_orders_fields(self) -> None:
        """✅ Order dict contains all required keys."""
        order = _make_order(ticket=550000002, symbol="EURUSD", type=2)
        mt5_mock._state.orders.append(order)

        result = get_orders()
        assert len(result) == 1
        d = result[0]

        required_keys = {
            "ticket", "symbol", "type", "type_str",
            "volume_initial", "volume_current", "price_open",
            "sl", "tp", "state_str",
        }
        assert required_keys.issubset(d.keys())
        assert d["ticket"] == 550000002
        assert d["symbol"] == "EURUSD"

    # ── Positive: order type_str mapping ─────────────────────────────

    def test_get_orders_type_str(self) -> None:
        """✅ Type 2 = \"buy_limit\", type 3 = \"sell_limit\"."""
        buy_limit = _make_order(ticket=550000002, type=2)
        sell_limit = _make_order(ticket=550000003, type=3)
        mt5_mock._state.orders.extend([buy_limit, sell_limit])

        result = get_orders()
        result.sort(key=lambda o: o["ticket"])

        assert result[0]["type"] == 2
        assert result[0]["type_str"] == "buy_limit"
        assert result[1]["type"] == 3
        assert result[1]["type_str"] == "sell_limit"

    # ── Positive: order state_str mapping ────────────────────────────

    def test_get_orders_state_str(self) -> None:
        """✅ State 0 = \"started\", state 4 = \"filled\"."""
        started = _make_order(ticket=550000002, state=0)
        filled = _make_order(ticket=550000003, state=4)
        mt5_mock._state.orders.extend([started, filled])

        result = get_orders()
        result.sort(key=lambda o: o["ticket"])

        assert result[0]["state"] == 0
        assert result[0]["state_str"] == "started"
        assert result[1]["state"] == 4
        assert result[1]["state_str"] == "filled"

    # ── Positive: get_order by ticket ────────────────────────────────

    def test_get_order_by_ticket(self) -> None:
        """✅ Returns an order dict for a valid ticket."""
        order = _make_order(ticket=550000002, symbol="EURUSD")
        mt5_mock._state.orders.append(order)

        result = get_order(ticket=550000002)

        assert isinstance(result, dict)
        assert result["ticket"] == 550000002

    # ── Negative: get_order for non-existent ticket ──────────────────

    def test_get_order_not_found(self) -> None:
        """❌ Returns ``None`` when ticket does not exist."""
        result = get_order(ticket=999999999)
        assert result is None

    # ── Edge case: orders with all possible type values (0-5) ────────

    def test_get_orders_all_types(self) -> None:
        """✅ Orders with types 0-5 produce correct ``type_str`` values."""
        type_map = {
            0: "buy",
            1: "sell",
            2: "buy_limit",
            3: "sell_limit",
            4: "buy_stop",
            5: "sell_stop",
        }
        for type_val, expected_str in type_map.items():
            order = _make_order(ticket=5500100 + type_val, type=type_val)
            mt5_mock._state.orders.append(order)

        result = get_orders()
        result.sort(key=lambda o: o["ticket"])

        assert len(result) == 6
        for d in result:
            assert d["type_str"] == type_map[d["type"]], (
                f"Expected type_str={type_map[d['type']]!r} for type={d['type']}, "
                f"got {d['type_str']!r}"
            )


# ═══════════════════════════════════════════════════════════════════════
# History Tests
# ═══════════════════════════════════════════════════════════════════════


class TestHistory:
    """Tests for ``get_history`` and ``get_orders_history``."""

    # ── Positive: default 7-day range returns data ───────────────────

    def test_get_history_default(self) -> None:
        """✅ Returns history without explicit dates (default 7-day range)."""
        deal = _make_deal(ticket=500000001)
        mt5_mock._state.history_deals.append(deal)

        result = get_history()

        assert len(result) == 1
        assert result[0]["ticket"] == 500000001

    # ── Positive: specific date range ────────────────────────────────

    def test_get_history_with_dates(self) -> None:
        """✅ Accepts explicit ``date_from`` and ``date_to`` parameters."""
        deal = _make_deal(ticket=500000001, symbol="XAUUSD", profit=150.0)
        mt5_mock._state.history_deals.append(deal)

        result = get_history(
            date_from=datetime(2024, 1, 1),
            date_to=datetime(2024, 12, 31),
        )

        assert len(result) == 1
        assert result[0]["symbol"] == "XAUUSD"
        assert result[0]["profit"] == 150.0

    # ── Positive: empty history returns empty list ───────────────────

    def test_get_history_empty(self) -> None:
        """✅ No deal history returns an empty list."""
        result = get_history()
        assert result == []

    # ── Negative: failure returns empty list ─────────────────────────

    def test_get_history_failure(self) -> None:
        """❌ Returns ``[]`` when ``history_deals_get`` returns ``None``."""
        mt5_mock._state.initialized = False

        result = get_history()

        assert result == []

    # ── Positive: all required fields in deal dict ───────────────────

    def test_get_history_fields(self) -> None:
        """✅ Deal dict contains all required keys."""
        deal = _make_deal(
            ticket=500000001,
            symbol="EURUSD",
            type=0,
            volume=0.1,
            price=1.10500,
            profit=25.0,
            commission=-5.0,
            swap=0.0,
        )
        mt5_mock._state.history_deals.append(deal)

        result = get_history()
        assert len(result) == 1
        d = result[0]

        required_keys = {
            "ticket", "symbol", "type", "type_str",
            "volume", "price", "profit", "time",
            "commission", "swap",
        }
        assert required_keys.issubset(d.keys())
        assert d["ticket"] == 500000001
        assert d["symbol"] == "EURUSD"
        assert d["volume"] == 0.1
        assert d["price"] == 1.10500
        assert d["profit"] == 25.0

    # ── Positive: deal type_str mapping ──────────────────────────────

    def test_get_history_deal_types(self) -> None:
        """✅ Deal type 0 = \"buy\", type 1 = \"sell\"."""
        buy_deal = _make_deal(ticket=500000001, type=0)
        sell_deal = _make_deal(ticket=500000002, type=1)
        mt5_mock._state.history_deals.extend([buy_deal, sell_deal])

        result = get_history()
        result.sort(key=lambda d: d["ticket"])

        assert result[0]["type"] == 0
        assert result[0]["type_str"] == "buy"
        assert result[1]["type"] == 1
        assert result[1]["type_str"] == "sell"

    # ── Positive: get_orders_history returns data ────────────────────

    def test_get_orders_history(self) -> None:
        """✅ Returns order history when historical orders exist."""
        hist_order = _make_order(
            ticket=550000002,
            symbol="EURUSD",
            type=2,
            state=4,
            volume_initial=0.1,
        )
        mt5_mock._state.history_orders.append(hist_order)

        result = get_orders_history()

        assert len(result) == 1
        assert result[0]["ticket"] == 550000002
        assert result[0]["symbol"] == "EURUSD"

    # ── Positive: empty order history returns empty list ─────────────

    def test_get_orders_history_empty(self) -> None:
        """✅ No order history returns an empty list."""
        result = get_orders_history()
        assert result == []

    # ── Negative: failure returns empty list ─────────────────────────

    def test_get_orders_history_failure(self) -> None:
        """❌ Returns ``[]`` when ``history_orders_get`` returns ``None``."""
        mt5_mock._state.initialized = False

        result = get_orders_history()

        assert result == []

    # ── Positive: all required fields in historical order dict ───────

    def test_get_orders_history_fields(self) -> None:
        """✅ Historical order dict contains all required keys."""
        hist_order = _make_order(
            ticket=550000002,
            symbol="EURUSD",
            type=2,
            state=4,
            volume_initial=0.1,
            volume_current=0.0,
            price_open=1.10000,
            profit=15.0,
        )
        mt5_mock._state.history_orders.append(hist_order)

        result = get_orders_history()
        assert len(result) == 1
        d = result[0]

        required_keys = {
            "ticket", "symbol", "type", "type_str",
            "state", "volume_initial", "volume_current",
            "price_open", "sl", "tp", "profit",
            "time_setup", "time_done", "commission", "swap",
        }
        assert required_keys.issubset(d.keys())
        assert d["ticket"] == 550000002
        assert d["type"] == 2
        assert d["state"] == 4
        assert d["profit"] == 15.0

    # ── Edge case: deal with various entry / reason values ───────────

    def test_get_history_deal_all_entry_reason(self) -> None:
        """✅ Deals preserve entry and reason enum mappings."""
        deal_in = _make_deal(ticket=500000001, entry=0, reason=0)
        deal_out = _make_deal(ticket=500000002, entry=1, reason=1)
        deal_inout = _make_deal(ticket=500000003, entry=2, reason=7)
        mt5_mock._state.history_deals.extend([deal_in, deal_out, deal_inout])

        result = get_history()
        result.sort(key=lambda d: d["ticket"])

        assert result[0]["entry"] == 0
        assert result[0]["entry_str"] == "entry_in"
        assert result[0]["reason"] == 0
        assert result[0]["reason_str"] == "client"

        assert result[1]["entry"] == 1
        assert result[1]["entry_str"] == "entry_out"
        assert result[1]["reason"] == 1
        assert result[1]["reason_str"] == "expert"

        assert result[2]["entry"] == 2
        assert result[2]["entry_str"] == "entry_inout"
        assert result[2]["reason"] == 7
        assert result[2]["reason_str"] == "split"
