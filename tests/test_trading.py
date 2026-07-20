"""Comprehensive pytest tests for the ``mt5_exness.trading`` module.

Tests cover:
- Order validation and margin checks
- Market and pending order placement
- Position and order modification/cancellation
- Position closing (single, by symbol, all, partial)
- Risk calculations (position size, pip value, risk/reward, account metrics)
- Edge cases (null results, zero deviation, duplicate comments)

All tests use the ``tests.mocks.mt5_mock`` module patched via ``sys.modules``
to eliminate external MT5 dependencies.
"""

# ruff: noqa: E402 — imports after sys.modules patching required for mock

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

import tests.mocks.mt5_mock as mt5_mock

# ── Patch MetaTrader5 BEFORE importing the trading modules ────────────
sys.modules["MetaTrader5"] = mt5_mock

from mt5_exness.exceptions import TradingError, ValidationError  # noqa: E402
from mt5_exness.trading.orders import (  # noqa: E402
    _process_result,
    cancel_order,
    modify_order,
    modify_position,
    place_market_order,
    place_pending_order,
)
from mt5_exness.trading.positions import (  # noqa: E402
    close_all_positions,
    close_position,
    close_position_partial,
    close_positions_by_symbol,
)
from mt5_exness.trading.risk import (  # noqa: E402
    calculate_pips_value,
    calculate_position_size,
    calculate_risk_reward,
    get_account_risk_metrics,
)
from mt5_exness.trading.validation import (  # noqa: E402
    check_daily_loss,
    check_margin,
    validate_order,
)


# ═══════════════════════════════════════════════════════════════════════
# Test Data Helpers
# ═══════════════════════════════════════════════════════════════════════

def _add_position(
    *,
    ticket: int = 550000001,
    symbol: str = "EURUSD",
    pos_type: int = 0,  # 0 = buy (ORDER_TYPE_BUY)
    volume: float = 0.1,
    price_open: float = 1.10500,
    sl: float = 0.0,
    tp: float = 0.0,
    magic: int = 0,
    comment: str = "",
    profit: float = 0.0,
) -> mt5_mock.Position:
    """Append a Position named tuple to the mock state and return it."""
    pos = mt5_mock.Position(
        ticket=ticket,
        symbol=symbol,
        magic=magic,
        identifier=ticket,
        time=0,
        time_msc=0,
        time_update=0,
        time_update_msc=0,
        type=pos_type,
        volume=volume,
        price_open=price_open,
        sl=sl,
        tp=tp,
        price_current=price_open,
        commission=0.0,
        swap=0.0,
        profit=profit,
        comment=comment,
        external_id="",
    )
    mt5_mock._state.positions.append(pos)
    return pos


def _add_order(
    *,
    ticket: int = 550000001,
    symbol: str = "EURUSD",
    order_type: int = 2,  # 2 = buy_limit
    volume: float = 0.1,
    price_open: float = 1.10000,
    sl: float = 0.0,
    tp: float = 0.0,
    magic: int = 0,
    comment: str = "",
) -> mt5_mock.Order:
    """Append an Order named tuple to the mock state and return it."""
    order = mt5_mock.Order(
        ticket=ticket,
        symbol=symbol,
        magic=magic,
        identifier=ticket,
        time_setup=0,
        time_setup_msc=0,
        time_done=0,
        time_done_msc=0,
        time_expiration=0,
        type=order_type,
        state=0,
        volume_initial=volume,
        volume_current=volume,
        price_open=price_open,
        sl=sl,
        tp=tp,
        price_stop_limit=0.0,
        commission=0.0,
        swap=0.0,
        profit=0.0,
        comment=comment,
        external_id="",
    )
    mt5_mock._state.orders.append(order)
    return order


def _make_account_info(
    balance: float = 10000.0,
    equity: float = 10000.0,
    margin: float = 0.0,
    margin_free: float = 10000.0,
    margin_level: float = 0.0,
    profit: float = 0.0,
    leverage: int = 100,
    currency: str = "USD",
) -> mt5_mock.AccountInfo:
    """Create a custom AccountInfo named tuple with sensible defaults."""
    return mt5_mock.AccountInfo(
        login=12345678,
        name="Test Trader",
        server="Exness-MT5Trial",
        currency=currency,
        company="Exness",
        balance=balance,
        equity=equity,
        margin=margin,
        margin_free=margin_free,
        margin_level=margin_level,
        margin_so_call=50.0,
        margin_so_so=30.0,
        margin_mode=2,
        trade_mode=0,
        leverage=leverage,
        limit_orders=200,
        profit=profit,
        credit=0.0,
        fifo_close=False,
    )


# ═══════════════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════════════

@pytest.fixture(autouse=True)
def _reset_mock() -> None:
    """Reset the MT5 mock before every test."""
    mt5_mock.reset()


# ═══════════════════════════════════════════════════════════════════════
# 1.  test_validate_order_valid
# ═══════════════════════════════════════════════════════════════════════

class TestValidateOrder:
    """Tests for ``validate_order`` — order parameter validation."""

    def test_validate_order_valid(self) -> None:
        """✅ Positive: valid symbol, volume, and side should not raise."""
        # Expected to pass without exception
        validate_order("EURUSD", 0.1, "buy")

    def test_validate_order_valid_sell_side(self) -> None:
        """✅ Positive: 'sell' side should also be valid."""
        validate_order("EURUSD", 0.1, "sell")

    def test_validate_order_invalid_side(self) -> None:
        """❌ Negative: invalid side raises ValidationError."""
        with pytest.raises(ValidationError) as excinfo:
            validate_order("EURUSD", 0.1, "invalid")
        assert "invalid" in str(excinfo.value).lower() or "invalid" in excinfo.value.message.lower()

    def test_validate_order_zero_volume(self) -> None:
        """❌ Negative: zero volume raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_order("EURUSD", 0.0, "buy")

    def test_validate_order_negative_volume(self) -> None:
        """❌ Negative: negative volume raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_order("EURUSD", -0.1, "buy")

    def test_validate_order_volume_too_small(self) -> None:
        """❌ Negative: volume below symbol minimum raises ValidationError."""
        with pytest.raises(ValidationError) as excinfo:
            validate_order("EURUSD", 0.001, "buy")
        assert "below minimum" in str(excinfo.value).lower() or "below minimum" in excinfo.value.message.lower()

    def test_validate_order_volume_too_large(self) -> None:
        """❌ Negative: volume above symbol maximum raises ValidationError."""
        with pytest.raises(ValidationError) as excinfo:
            validate_order("EURUSD", 200.0, "buy")
        assert "exceeds maximum" in str(excinfo.value).lower() or "exceeds maximum" in excinfo.value.message.lower()

    def test_validate_order_symbol_not_found(self) -> None:
        """❌ Negative: non-existent symbol raises ValidationError."""
        with pytest.raises(ValidationError):
            validate_order("NONEXISTENT", 0.1, "buy")


# ═══════════════════════════════════════════════════════════════════════
# 2.  test_check_margin_*
# ═══════════════════════════════════════════════════════════════════════

class TestCheckMargin:
    """Tests for ``check_margin`` — margin sufficiency and position limits."""

    def test_check_margin_sufficient(self) -> None:
        """✅ Positive: enough free margin — no exception."""
        # Default account has $10,000 free margin; EURUSD 0.1 buy needs ~$110
        check_margin("EURUSD", 0.1, "buy")

    def test_check_margin_insufficient(self) -> None:
        """❌ Negative: insufficient free margin raises ValidationError."""
        mt5_mock.configure(account_info=_make_account_info(margin_free=10.0))
        with pytest.raises(ValidationError) as excinfo:
            check_margin("EURUSD", 0.1, "buy")
        msg = str(excinfo.value).lower() + excinfo.value.message.lower()
        assert "insufficient margin" in msg or "margin" in msg

    def test_check_margin_max_positions(self) -> None:
        """❌ Negative: at maximum position count raises ValidationError."""
        # Default max positions is 10; add 10 positions to hit the limit
        for i in range(10):
            _add_position(ticket=550000001 + i, symbol="EURUSD")
        with pytest.raises(ValidationError) as excinfo:
            check_margin("EURUSD", 0.1, "buy")
        msg = str(excinfo.value).lower() + excinfo.value.message.lower()
        assert "maximum positions" in msg or "max positions" in msg or "reached" in msg

    def test_check_margin_max_position_size(self) -> None:
        """❌ Negative: volume exceeds max position size raises ValidationError."""
        # Need to set max_position_size to a controlled value
        with patch("mt5_exness.trading.validation.get_settings") as mock_gs:
            mock_settings = MagicMock()
            mock_settings.configure_mock(
                trading_max_positions=10,
                trading_max_position_size=0.5,  # Small max
                trading_max_daily_loss=0.0,
                trading_default_slippage=10,
                trading_risk_per_trade=2.0,
            )
            mock_gs.return_value = mock_settings
            with pytest.raises(ValidationError) as excinfo:
                check_margin("EURUSD", 1.0, "buy")
            msg = str(excinfo.value).lower() + excinfo.value.message.lower()
            assert "exceeds max" in msg or "max position size" in msg


# ═══════════════════════════════════════════════════════════════════════
# 3.  test_check_daily_loss_*
# ═══════════════════════════════════════════════════════════════════════

class TestCheckDailyLoss:
    """Tests for ``check_daily_loss`` — daily loss limit checking."""

    def test_check_daily_loss_no_limit(self) -> None:
        """✅ Positive: max_daily_loss=0 means no limit — returns True."""
        # Default has trading_max_daily_loss=0
        assert check_daily_loss() is True

    def test_check_daily_loss_under_limit(self) -> None:
        """✅ Positive: current profit inside limit — returns True."""
        with patch("mt5_exness.trading.validation.get_settings") as mock_gs:
            mock_settings = MagicMock()
            mock_settings.configure_mock(trading_max_daily_loss=1000)
            mock_gs.return_value = mock_settings
            mt5_mock.configure(account_info=_make_account_info(profit=-200.0))
            assert check_daily_loss() is True

    def test_check_daily_loss_exceeded(self) -> None:
        """❌ Negative: loss exceeds daily limit — returns False."""
        with patch("mt5_exness.trading.validation.get_settings") as mock_gs:
            mock_settings = MagicMock()
            mock_settings.configure_mock(trading_max_daily_loss=500)
            mock_gs.return_value = mock_settings
            mt5_mock.configure(account_info=_make_account_info(profit=-1000.0))
            assert check_daily_loss() is False


# ═══════════════════════════════════════════════════════════════════════
# 4.  test_place_market_order_*
# ═══════════════════════════════════════════════════════════════════════

class TestPlaceMarketOrder:
    """Tests for ``place_market_order`` — placing buy/sell orders."""

    def test_place_market_order_buy(self) -> None:
        """✅ Positive: successful buy returns result with ticket."""
        result = place_market_order("EURUSD", 0.1, "buy")
        assert result["success"] is True
        assert isinstance(result["ticket"], int)
        assert result["ticket"] > 0
        assert result["volume"] == 0.1

    def test_place_market_order_sell(self) -> None:
        """✅ Positive: successful sell returns result with ticket."""
        result = place_market_order("EURUSD", 0.1, "sell")
        assert result["success"] is True
        assert isinstance(result["ticket"], int)

    def test_place_market_order_with_sl_tp(self) -> None:
        """✅ Positive: stop loss and take profit parameters are accepted."""
        result = place_market_order("EURUSD", 0.1, "buy", sl=1.10000, tp=1.11000)
        assert result["success"] is True

    def test_place_market_order_with_zero_deviation(self) -> None:
        """✅ Positive: zero deviation should not cause errors."""
        result = place_market_order("EURUSD", 0.1, "buy", deviation=0)
        assert result["success"] is True

    def test_place_market_order_rejected(self) -> None:
        """❌ Negative: order rejected by broker raises TradingError."""
        mt5_mock.configure(order_send_retcode=10004)  # Requote
        with pytest.raises(TradingError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_place_market_order_not_enough_money(self) -> None:
        """❌ Negative: retcode 10019 (no money) raises TradingError."""
        mt5_mock.configure(order_send_retcode=10019)
        with pytest.raises(TradingError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_place_market_order_invalid_volume(self) -> None:
        """❌ Negative: retcode 10014 (invalid volume) raises ValidationError."""
        mt5_mock.configure(order_send_retcode=10014)
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_place_market_order_invalid_side(self) -> None:
        """❌ Negative: invalid side before MT5 call raises ValidationError."""
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 0.1, "invalid_side")

    def test_place_market_order_symbol_not_found(self) -> None:
        """❌ Negative: non-existent symbol raises ValidationError."""
        with pytest.raises(ValidationError):
            place_market_order("NONEXISTENT", 0.1, "buy")

    def test_place_market_order_custom_comment(self) -> None:
        """✅ Positive: custom comment is accepted."""
        result = place_market_order("EURUSD", 0.1, "buy", comment="my-test-order")
        assert result["success"] is True

    def test_place_market_order_magic_number(self) -> None:
        """✅ Positive: magic number is accepted."""
        result = place_market_order("EURUSD", 0.1, "buy", magic=123456)
        assert result["success"] is True


# ═══════════════════════════════════════════════════════════════════════
# 5.  test_place_pending_order_*
# ═══════════════════════════════════════════════════════════════════════

class TestPlacePendingOrder:
    """Tests for ``place_pending_order`` — placing limit/stop orders."""

    def test_place_pending_order_buy_limit(self) -> None:
        """✅ Positive: buy limit pending order returns result with ticket."""
        result = place_pending_order("EURUSD", 0.1, "buy", "buy_limit", price=1.10000)
        assert result["success"] is True
        assert isinstance(result["ticket"], int)

    def test_place_pending_order_sell_limit(self) -> None:
        """✅ Positive: sell limit pending order succeeds."""
        result = place_pending_order("EURUSD", 0.1, "sell", "sell_limit", price=1.11000)
        assert result["success"] is True

    def test_place_pending_order_buy_stop(self) -> None:
        """✅ Positive: buy stop pending order succeeds."""
        result = place_pending_order("EURUSD", 0.1, "buy", "buy_stop", price=1.12000)
        assert result["success"] is True

    def test_place_pending_order_sell_stop(self) -> None:
        """✅ Positive: sell stop pending order succeeds."""
        result = place_pending_order("EURUSD", 0.1, "sell", "sell_stop", price=1.09000)
        assert result["success"] is True

    def test_place_pending_order_invalid_type(self) -> None:
        """❌ Negative: invalid pending order type raises ValidationError."""
        with pytest.raises(ValidationError) as excinfo:
            place_pending_order("EURUSD", 0.1, "buy", "invalid_type", price=1.10000)
        msg = str(excinfo.value).lower() + excinfo.value.message.lower()
        assert "invalid" in msg and "order type" in msg

    def test_place_pending_order_with_expiration(self) -> None:
        """✅ Positive: expiration datetime is accepted."""
        expiry = datetime.now() + timedelta(days=7)
        result = place_pending_order(
            "EURUSD", 0.1, "buy", "buy_limit",
            price=1.10000, expiration=expiry,
        )
        assert result["success"] is True

    def test_place_pending_order_with_sl_tp(self) -> None:
        """✅ Positive: SL/TP on pending order are accepted."""
        result = place_pending_order(
            "EURUSD", 0.1, "buy", "buy_limit",
            price=1.10000, sl=1.09500, tp=1.11000,
        )
        assert result["success"] is True

    def test_place_pending_order_rejected(self) -> None:
        """❌ Negative: pending order rejected raises TradingError."""
        mt5_mock.configure(order_send_retcode=10006)  # Request rejected
        with pytest.raises(TradingError):
            place_pending_order("EURUSD", 0.1, "buy", "buy_limit", price=1.10000)


# ═══════════════════════════════════════════════════════════════════════
# 6.  test_modify_position_*
# ═══════════════════════════════════════════════════════════════════════

class TestModifyPosition:
    """Tests for ``modify_position`` — modifying SL/TP on open positions."""

    def test_modify_position(self) -> None:
        """✅ Positive: modify SL/TP on an existing position."""
        _add_position(ticket=550000001, symbol="EURUSD")
        result = modify_position(ticket=550000001, sl=1.10000, tp=1.12000)
        assert result["success"] is True

    def test_modify_position_sl_only(self) -> None:
        """✅ Positive: modify only the stop loss."""
        _add_position(ticket=550000001, symbol="EURUSD")
        result = modify_position(ticket=550000001, sl=1.09500)
        assert result["success"] is True

    def test_modify_position_tp_only(self) -> None:
        """✅ Positive: modify only the take profit."""
        _add_position(ticket=550000001, symbol="EURUSD")
        result = modify_position(ticket=550000001, tp=1.11500)
        assert result["success"] is True

    def test_modify_position_not_found(self) -> None:
        """❌ Negative: non-existent ticket raises TradingError."""
        with pytest.raises(TradingError) as excinfo:
            modify_position(ticket=999999999, sl=1.10000)
        assert "not found" in str(excinfo.value).lower() or "not found" in excinfo.value.message.lower()


# ═══════════════════════════════════════════════════════════════════════
# 7.  test_modify_order_*
# ═══════════════════════════════════════════════════════════════════════

class TestModifyOrder:
    """Tests for ``modify_order`` — modifying pending orders."""

    def test_modify_order(self) -> None:
        """✅ Positive: modify pending order price and SL/TP."""
        _add_order(ticket=550000001, symbol="EURUSD")
        result = modify_order(ticket=550000001, price=1.10500, sl=1.10000, tp=1.11500)
        assert result["success"] is True

    def test_modify_order_price_only(self) -> None:
        """✅ Positive: modify only the price of a pending order."""
        _add_order(ticket=550000001, symbol="EURUSD")
        result = modify_order(ticket=550000001, price=1.10800)
        assert result["success"] is True

    def test_modify_order_with_expiration(self) -> None:
        """✅ Positive: modify expiration on a pending order."""
        _add_order(ticket=550000001, symbol="EURUSD")
        expiry = datetime.now() + timedelta(days=14)
        result = modify_order(ticket=550000001, price=1.10500, expiration=expiry)
        assert result["success"] is True

    def test_modify_order_not_found(self) -> None:
        """❌ Negative: non-existent order ticket raises TradingError."""
        with pytest.raises(TradingError) as excinfo:
            modify_order(ticket=999999999, price=1.10500)
        assert "not found" in str(excinfo.value).lower() or "not found" in excinfo.value.message.lower()


# ═══════════════════════════════════════════════════════════════════════
# 8.  test_cancel_order_*
# ═══════════════════════════════════════════════════════════════════════

class TestCancelOrder:
    """Tests for ``cancel_order`` — removing pending orders."""

    def test_cancel_order(self) -> None:
        """✅ Positive: cancel an existing pending order."""
        _add_order(ticket=550000001, symbol="EURUSD")
        result = cancel_order(ticket=550000001)
        assert result["success"] is True

    def test_cancel_order_not_found(self) -> None:
        """❌ Negative: non-existent order raises TradingError."""
        with pytest.raises(TradingError) as excinfo:
            cancel_order(ticket=999999999)
        assert "not found" in str(excinfo.value).lower() or "not found" in excinfo.value.message.lower()


# ═══════════════════════════════════════════════════════════════════════
# 9.  test_close_position_*
# ═══════════════════════════════════════════════════════════════════════

class TestClosePosition:
    """Tests for ``close_position`` — closing a single position."""

    def test_close_position(self) -> None:
        """✅ Positive: close an existing open position."""
        _add_position(ticket=550000001, symbol="EURUSD")
        result = close_position(ticket=550000001)
        assert result["success"] is True

    def test_close_position_not_found(self) -> None:
        """❌ Negative: non-existent position raises TradingError."""
        with pytest.raises(TradingError) as excinfo:
            close_position(ticket=999999999)
        assert "not found" in str(excinfo.value).lower() or "not found" in excinfo.value.message.lower()


# ═══════════════════════════════════════════════════════════════════════
# 10. test_close_positions_by_symbol_*
# ═══════════════════════════════════════════════════════════════════════

class TestClosePositionsBySymbol:
    """Tests for ``close_positions_by_symbol`` — closing all positions for a symbol."""

    def test_close_positions_by_symbol(self) -> None:
        """✅ Positive: close all positions for a given symbol."""
        _add_position(ticket=550000001, symbol="EURUSD")
        _add_position(ticket=550000002, symbol="EURUSD")
        _add_position(ticket=550000003, symbol="GBPUSD")  # Different symbol
        results = close_positions_by_symbol("EURUSD")
        assert len(results) == 2
        assert all(r["success"] is True for r in results)

    def test_close_positions_by_symbol_no_positions(self) -> None:
        """✅ Positive: no positions for symbol returns empty list."""
        results = close_positions_by_symbol("EURUSD")
        assert results == []

    def test_close_positions_by_symbol_three_positions(self) -> None:
        """✅ Positive: close all three positions for a symbol."""
        _add_position(ticket=550000001, symbol="EURUSD")
        _add_position(ticket=550000002, symbol="EURUSD")
        _add_position(ticket=550000003, symbol="EURUSD")
        results = close_positions_by_symbol("EURUSD")
        assert len(results) == 3
        assert all(r["success"] is True for r in results)


# ═══════════════════════════════════════════════════════════════════════
# 11. test_close_all_positions_*
# ═══════════════════════════════════════════════════════════════════════

class TestCloseAllPositions:
    """Tests for ``close_all_positions`` — closing every open position."""

    def test_close_all_positions(self) -> None:
        """✅ Positive: close all open positions."""
        _add_position(ticket=550000001, symbol="EURUSD")
        _add_position(ticket=550000002, symbol="GBPUSD")
        _add_position(ticket=550000003, symbol="XAUUSD")
        results = close_all_positions()
        assert len(results) == 3
        assert all(r["success"] is True for r in results)

    def test_close_all_positions_no_positions(self) -> None:
        """✅ Positive: no open positions returns empty list."""
        results = close_all_positions()
        assert results == []


# ═══════════════════════════════════════════════════════════════════════
# 12. test_close_position_partial_*
# ═══════════════════════════════════════════════════════════════════════

class TestClosePositionPartial:
    """Tests for ``close_position_partial`` — partially closing a position."""

    def test_close_position_partial(self) -> None:
        """✅ Positive: partial close with valid volume."""
        _add_position(ticket=550000001, symbol="EURUSD", volume=1.0)
        result = close_position_partial(ticket=550000001, volume=0.3)
        assert result["success"] is True

    def test_close_position_partial_exceeds_volume(self) -> None:
        """❌ Negative: requesting more than position volume raises ValidationError."""
        _add_position(ticket=550000001, symbol="EURUSD", volume=0.5)
        with pytest.raises(ValidationError) as excinfo:
            close_position_partial(ticket=550000001, volume=1.0)
        msg = str(excinfo.value).lower() + excinfo.value.message.lower()
        assert "cannot close" in msg or "only has" in msg or "volume" in msg

    def test_close_position_partial_not_found(self) -> None:
        """❌ Negative: non-existent position raises TradingError."""
        with pytest.raises(TradingError):
            close_position_partial(ticket=999999999, volume=0.1)


# ═══════════════════════════════════════════════════════════════════════
# 13. test_calculate_position_size_*
# ═══════════════════════════════════════════════════════════════════════

class TestCalculatePositionSize:
    """Tests for ``calculate_position_size`` — risk-based position sizing."""

    def test_calculate_position_size(self) -> None:
        """✅ Positive: basic calculation with default risk returns min lot."""
        # Default: balance=10000, risk=2% => risk_amount=200
        # Without SL: returns volume_min = 0.01
        size = calculate_position_size("EURUSD")
        assert size == 0.01

    def test_calculate_position_size_with_sl(self) -> None:
        """✅ Positive: with stop loss points calculates a larger size."""
        # risk_amount = 10000 * 2/100 = 200
        # sl_value = 100 * 0.00001 * 1.0 * 100000 = 100
        # size = 200 / 100 = 2.0, rounded to 0.01 step = 2.0
        size = calculate_position_size("EURUSD", stop_loss_points=100)
        assert size == pytest.approx(2.0)

    def test_calculate_position_size_clamped_to_min(self) -> None:
        """✅ Positive: very small calculated size is clamped to volume_min."""
        # Use tiny risk and large SL to force calculation below min
        size = calculate_position_size("EURUSD", risk_percent=0.01, stop_loss_points=10000)
        assert size == 0.01  # volume_min for EURUSD

    def test_calculate_position_size_clamped_to_max(self) -> None:
        """✅ Positive: very large calculated size is clamped to volume_max."""
        # Use huge risk to force above max
        size = calculate_position_size("EURUSD", risk_percent=999999, stop_loss_points=1)
        assert size == 100.0  # volume_max for EURUSD

    def test_calculate_position_size_no_account(self) -> None:
        """❌ Negative: not connected to MT5 raises ValidationError."""
        mt5_mock.configure(account_info=None)
        with pytest.raises(ValidationError) as excinfo:
            calculate_position_size("EURUSD")
        assert "not connected" in str(excinfo.value).lower() or "not connected" in excinfo.value.message.lower()

    def test_calculate_position_size_symbol_not_found(self) -> None:
        """❌ Negative: non-existent symbol raises ValidationError."""
        # Override symbol_info to return None for the lookup
        mt5_mock.configure(symbol_info=None)
        with pytest.raises(ValidationError) as excinfo:
            calculate_position_size("NONEXISTENT")
        assert "not found" in str(excinfo.value).lower() or "not found" in excinfo.value.message.lower()


# ═══════════════════════════════════════════════════════════════════════
# 14. test_calculate_pips_value_*
# ═══════════════════════════════════════════════════════════════════════

class TestCalculatePipsValue:
    """Tests for ``calculate_pips_value`` — monetary pip value."""

    def test_calculate_pips_value(self) -> None:
        """✅ Positive: correct pip value for EURUSD standard lot."""
        # tick_value=1.0, volume=1.0 => pip_value = 1.0 * 1.0 = 1.0
        value = calculate_pips_value("EURUSD", 1.0)
        assert value == 1.0

    def test_calculate_pips_value_mini_lot(self) -> None:
        """✅ Positive: correct pip value for 0.1 mini lot."""
        value = calculate_pips_value("EURUSD", 0.1)
        assert value == 0.1

    def test_calculate_pips_value_symbol_not_found(self) -> None:
        """✅ Positive: unknown symbol returns 0.0."""
        value = calculate_pips_value("NONEXISTENT", 1.0)
        assert value == 0.0


# ═══════════════════════════════════════════════════════════════════════
# 15. test_calculate_risk_reward_*
# ═══════════════════════════════════════════════════════════════════════

class TestCalculateRiskReward:
    """Tests for ``calculate_risk_reward`` — risk/reward ratio."""

    def test_calculate_risk_reward(self) -> None:
        """✅ Positive: basic R:R ratio for a long trade."""
        result = calculate_risk_reward(
            entry_price=1.10500,
            stop_loss=1.10000,
            take_profit=1.11500,
        )
        assert result["risk"] == pytest.approx(0.00500)
        assert result["reward"] == pytest.approx(0.01000)
        assert result["ratio"] == pytest.approx(2.0)

    def test_calculate_risk_reward_short_trade(self) -> None:
        """✅ Positive: R:R ratio for a short trade."""
        result = calculate_risk_reward(
            entry_price=1.10500,
            stop_loss=1.11000,
            take_profit=1.09500,
        )
        assert result["risk"] == pytest.approx(0.00500)
        assert result["reward"] == pytest.approx(0.01000)
        assert result["ratio"] == pytest.approx(2.0)

    def test_calculate_risk_reward_zero_risk(self) -> None:
        """✅ Positive: zero risk produces infinite ratio."""
        result = calculate_risk_reward(
            entry_price=1.10500,
            stop_loss=1.10500,  # Same as entry = zero risk
            take_profit=1.11500,
        )
        assert result["risk"] == 0.0
        assert result["reward"] == pytest.approx(0.01000)
        assert result["ratio"] == float("inf")

    def test_calculate_risk_reward_one_to_one(self) -> None:
        """✅ Positive: 1:1 risk/reward ratio."""
        result = calculate_risk_reward(
            entry_price=1.10500,
            stop_loss=1.10000,
            take_profit=1.11000,
        )
        assert result["ratio"] == pytest.approx(1.0)


# ═══════════════════════════════════════════════════════════════════════
# 16. test_get_account_risk_metrics_*
# ═══════════════════════════════════════════════════════════════════════

class TestGetAccountRiskMetrics:
    """Tests for ``get_account_risk_metrics`` — comprehensive risk snapshot."""

    def test_get_account_risk_metrics(self) -> None:
        """✅ Positive: returns dict with expected keys."""
        _add_position(ticket=550000001, symbol="EURUSD", volume=0.1, profit=50.0)
        _add_position(ticket=550000002, symbol="GBPUSD", volume=0.2, profit=-20.0)
        metrics = get_account_risk_metrics()
        expected_keys = {
            "balance", "equity", "margin", "free_margin", "margin_level",
            "open_positions", "total_volume", "total_profit", "leverage",
            "currency",
        }
        assert set(metrics.keys()) == expected_keys
        assert metrics["balance"] == 10000.0
        assert metrics["equity"] == 10000.0
        assert metrics["open_positions"] == 2
        assert metrics["total_volume"] == pytest.approx(0.3)  # 0.1 + 0.2 may have floating-point drift
        assert metrics["total_profit"] == 30.0  # 50 + (-20)
        assert metrics["leverage"] == 100
        assert metrics["currency"] == "USD"

    def test_get_account_risk_metrics_empty(self) -> None:
        """✅ Positive: no account info returns empty dict."""
        mt5_mock.configure(account_info=None)
        metrics = get_account_risk_metrics()
        assert metrics == {}

    def test_get_account_risk_metrics_no_positions(self) -> None:
        """✅ Positive: no positions returns zero counts."""
        metrics = get_account_risk_metrics()
        assert metrics["open_positions"] == 0
        assert metrics["total_volume"] == 0.0
        assert metrics["total_profit"] == 0.0


# ═══════════════════════════════════════════════════════════════════════
# 17. Edge Cases
# ═══════════════════════════════════════════════════════════════════════

class TestEdgeCases:
    """Edge-case tests for internal helpers and unusual scenarios."""

    def test_process_result_none(self) -> None:
        """❌ Negative: ``_process_result`` with ``None`` result raises TradingError."""
        with pytest.raises(TradingError) as excinfo:
            _process_result(None, "test_op", {"key": "value"})
        msg = str(excinfo.value).lower() + excinfo.value.message.lower()
        assert "no result" in msg

    def test_place_market_order_zero_deviation(self) -> None:
        """✅ Positive: market order with deviation=0 works correctly."""
        result = place_market_order("EURUSD", 0.1, "buy", deviation=0)
        assert result["success"] is True

    def test_multiple_orders_same_comment(self) -> None:
        """✅ Positive: multiple orders can share the same comment."""
        r1 = place_market_order("EURUSD", 0.1, "buy", comment="batch")
        r2 = place_market_order("GBPUSD", 0.2, "sell", comment="batch")
        assert r1["success"] is True
        assert r2["success"] is True

    def test_place_market_order_very_large_volume(self) -> None:
        """❌ Negative: volume beyond max raises ValidationError."""
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 99999.0, "buy")

    def test_place_market_order_very_small_volume(self) -> None:
        """❌ Negative: volume below min raises ValidationError."""
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 0.0001, "buy")

    def test_close_all_positions_empty(self) -> None:
        """✅ Positive: closing all with no positions returns empty list."""
        results = close_all_positions()
        assert results == []

    def test_close_positions_by_symbol_empty(self) -> None:
        """✅ Positive: closing by symbol with no matches returns empty list."""
        results = close_positions_by_symbol("EURUSD")
        assert results == []

    def test_modify_position_sl_tp_zero(self) -> None:
        """✅ Positive: modify position with SL=0, TP=0 (no change) succeeds."""
        _add_position(ticket=550000001, symbol="EURUSD")
        result = modify_position(ticket=550000001, sl=0.0, tp=0.0)
        assert result["success"] is True

    def test_calculate_risk_reward_zero_reward(self) -> None:
        """✅ Positive: zero reward yields ratio of zero."""
        result = calculate_risk_reward(
            entry_price=1.10500,
            stop_loss=1.10000,
            take_profit=1.10500,  # Same as entry = zero reward
        )
        assert result["reward"] == 0.0
        assert result["ratio"] == 0.0


# ═══════════════════════════════════════════════════════════════════════
# 18. Additional Negative Tests for Coverage
# ═══════════════════════════════════════════════════════════════════════

class TestAdditionalNegative:
    """Additional negative tests to ensure comprehensive error coverage."""

    def test_place_market_order_invalid_price_retcode(self) -> None:
        """❌ Negative: retcode 10015 (invalid price) raises ValidationError."""
        mt5_mock.configure(order_send_retcode=10015)
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_place_market_order_invalid_stops_retcode(self) -> None:
        """❌ Negative: retcode 10016 (invalid stops) raises ValidationError."""
        mt5_mock.configure(order_send_retcode=10016)
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_place_market_order_invalid_request_retcode(self) -> None:
        """❌ Negative: retcode 10013 (invalid request) raises ValidationError."""
        mt5_mock.configure(order_send_retcode=10013)
        with pytest.raises(ValidationError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_place_market_order_market_closed_retcode(self) -> None:
        """❌ Negative: retcode 10018 (market closed) raises TradingError."""
        mt5_mock.configure(order_send_retcode=10018)
        with pytest.raises(TradingError):
            place_market_order("EURUSD", 0.1, "buy")

    def test_check_margin_margin_calc_none(self) -> None:
        """✅ Positive: margin calculation returns None — check proceeds without error."""
        mt5_mock.configure(order_calc_margin=None)
        # Should not raise — the code logs a warning and returns
        check_margin("EURUSD", 0.1, "buy")

    def test_check_margin_account_info_none(self) -> None:
        """✅ Positive: account_info is None — check proceeds without error."""
        mt5_mock.configure(account_info=None)
        # Should not raise — the code logs a warning and returns
        check_margin("EURUSD", 0.1, "buy")

    def test_check_daily_loss_no_account_info(self) -> None:
        """✅ Positive: account_info is None — returns True."""
        mt5_mock.configure(account_info=None)
        assert check_daily_loss() is True

    def test_get_account_risk_metrics_with_margin(self) -> None:
        """✅ Positive: margin_level calculated correctly when margin > 0."""
        mt5_mock.configure(account_info=_make_account_info(
            balance=10000.0,
            equity=11000.0,
            margin=2000.0,
            margin_free=9000.0,
            margin_level=550.0,
        ))
        metrics = get_account_risk_metrics()
        assert metrics["margin"] == 2000.0
        assert metrics["free_margin"] == 9000.0
        assert metrics["margin_level"] == 550.0


# ═══════════════════════════════════════════════════════════════════════
# 19. Concurrent / Multiple Operations
# ═══════════════════════════════════════════════════════════════════════

class TestMultipleOperations:
    """Tests for sequential / batched trading operations."""

    def test_place_then_close_position(self) -> None:
        """✅ Positive: place a position, then close it."""
        # Create a position manually (placement is tested separately)
        _add_position(ticket=550000001, symbol="EURUSD", volume=0.1)
        # Close it
        result = close_position(ticket=550000001)
        assert result["success"] is True

    def test_place_then_modify_then_close(self) -> None:
        """✅ Positive: place, modify, then close a position."""
        _add_position(ticket=550000001, symbol="EURUSD")
        modify_result = modify_position(ticket=550000001, sl=1.10000, tp=1.12000)
        assert modify_result["success"] is True
        close_result = close_position(ticket=550000001)
        assert close_result["success"] is True

    def test_multiple_pending_orders_different_types(self) -> None:
        """✅ Positive: place several pending orders of different types."""
        r1 = place_pending_order("EURUSD", 0.1, "buy", "buy_limit", price=1.09500)
        r2 = place_pending_order("EURUSD", 0.1, "sell", "sell_limit", price=1.11500)
        r3 = place_pending_order("EURUSD", 0.1, "buy", "buy_stop", price=1.11500)
        assert r1["success"] is True
        assert r2["success"] is True
        assert r3["success"] is True

    def test_multiple_orders_increasing_tickets(self) -> None:
        """✅ Positive: sequential orders get increasing ticket numbers."""
        r1 = place_market_order("EURUSD", 0.1, "buy")
        r2 = place_market_order("GBPUSD", 0.1, "sell")
        assert r2["ticket"] > r1["ticket"]
