"""Comprehensive tests for the ``mt5_exness.market`` module.

Covers all public functions in:
- ``mt5_exness.market.symbols``
- ``mt5_exness.market.rates``
- ``mt5_exness.market.ticks``
- ``mt5_exness.market.serializers``

Uses the ``tests.mocks.mt5_mock`` module as a drop-in replacement for the
real ``MetaTrader5`` package via ``sys.modules`` patching.
"""

# ruff: noqa: E402 — imports after sys.modules patching required for mock

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

import tests.mocks.mt5_mock as mt5_mock

# ---------------------------------------------------------------------------
# Patch MetaTrader5 BEFORE importing the market modules under test
# ---------------------------------------------------------------------------
sys.modules["MetaTrader5"] = mt5_mock

from mt5_exness.market.symbols import (  # noqa: E402
    get_symbol_info,
    get_symbols,
    get_watchlist_symbols,
    select_symbol,
)
from mt5_exness.market.rates import get_rates, get_rates_range, get_rates_since  # noqa: E402
from mt5_exness.market.ticks import get_tick, get_ticks_from, get_ticks_range  # noqa: E402
from mt5_exness.market.serializers import (  # noqa: E402
    _rate_to_dict,
    _symbol_info_to_dict,
    _tick_to_dict,
    _ts_to_iso,
)
from mt5_exness.config import Timeframe  # noqa: E402
from mt5_exness.exceptions import MarketDataError  # noqa: E402


# ===================================================================
# Fixtures
# ===================================================================


@pytest.fixture(autouse=True)
def reset_mt5_mock() -> None:
    """Reset the MT5 mock before every test."""
    mt5_mock.reset()


@pytest.fixture(autouse=True)
def mock_settings(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Mock ``get_settings`` only in modules that import it.

    ``rates.py`` and ``ticks.py`` do **not** import ``get_settings``,
    so only ``symbols.py`` is patched.
    """
    settings = MagicMock()
    settings.symbols_suffixes = ["", ".m", ".c", ".z", ".r"]
    settings.symbols_watchlist = [
        "EURUSD",
        "GBPUSD",
        "XAUUSD",
        "BTCUSD",
        "ETHUSD",
    ]
    monkeypatch.setattr(
        "mt5_exness.market.symbols.get_settings", lambda: settings
    )
    return settings


# ===================================================================
# Symbols — get_symbols
# ===================================================================


class TestGetSymbols:
    """Tests for ``get_symbols()``."""

    def test_get_symbols(self) -> None:
        """✅ Positive: returns a list of symbol info dicts."""
        result = get_symbols()
        assert isinstance(result, list)
        assert len(result) > 0

        # Every entry must have a "name" key
        for entry in result:
            assert "name" in entry
            assert isinstance(entry["name"], str)

        # Verify we got the three default symbols from the mock
        names = {e["name"] for e in result}
        assert "EURUSD" in names
        assert "GBPUSD" in names
        assert "XAUUSD" in names

    def test_get_symbols_failure(self) -> None:
        """❌ Negative: ``symbols_get`` returns ``None`` → raises ``MarketDataError``."""
        mt5_mock.configure(initialize=False)
        with pytest.raises(MarketDataError) as excinfo:
            get_symbols()
        assert "Failed to get symbols" in str(excinfo.value)

    def test_get_symbols_empty(self) -> None:
        """⚠️  Edge case: ``symbols_get`` returns an empty tuple → empty list."""
        mt5_mock.configure(symbols_get=())
        result = get_symbols()
        assert result == []


# ===================================================================
# Symbols — get_symbol_info
# ===================================================================


class TestGetSymbolInfo:
    """Tests for ``get_symbol_info()``."""

    def expected_keys(self) -> set[str]:
        """Return the set of keys every symbol info dict must contain."""
        return {
            "name",
            "description",
            "path",
            "currency_base",
            "currency_profit",
            "currency_margin",
            "digits",
            "point",
            "spread",
            "contract_size",
            "bid",
            "ask",
            "high",
            "low",
            "volume",
            "time",
        }

    def test_get_symbol_info(self) -> None:
        """✅ Positive: existing symbol returns info dict with expected keys."""
        result = get_symbol_info("EURUSD")
        assert result is not None
        assert result["name"] == "EURUSD"
        assert result["description"] == "Euro vs US Dollar"
        assert result["digits"] == 5
        assert result["bid"] == 1.10500
        assert result["ask"] == 1.10510

        # Verify all critical keys are present
        for key in self.expected_keys():
            assert key in result, f"Missing key: {key}"

    def test_get_symbol_info_not_found(self) -> None:
        """❌ Negative: non-existent symbol returns ``None``."""
        result = get_symbol_info("NOTREAL")
        assert result is None

    def test_get_symbol_info_exness_suffix(self) -> None:
        """✅ Positive: symbol found with Exness suffix (e.g., ``.m``, ``.c``).

        The mock's ``symbol_info`` internally strips the suffix and
        looks up the base symbol, simulating how Exness serves the
        same instrument under multiple suffix variants.
        """
        result = get_symbol_info("EURUSD.m")
        assert result is not None
        assert result["name"] == "EURUSD"
        # The mock returns the base symbol even when queried with a suffix

    def test_get_symbol_info_not_found_with_suffixes(self) -> None:
        """⚠️  Edge case: non-existent symbol after suffix fallback returns ``None``."""
        # Configure symbol_info to always return None, then the suffix
        # loop in get_symbol_info will try each configured suffix.
        # The mock's internal suffix handling will also return None for
        # symbols that aren't in the default set.
        result = get_symbol_info("NONEXISTENT")
        assert result is None


# ===================================================================
# Symbols — get_watchlist_symbols
# ===================================================================


class TestGetWatchlistSymbols:
    """Tests for ``get_watchlist_symbols()``."""

    def test_get_watchlist_symbols(self) -> None:
        """✅ Positive: returns configured watchlist symbols.

        Three symbols out of the watchlist match the mock defaults
        (EURUSD, GBPUSD, XAUUSD).  BTCUSD and ETHUSD are not in the
        mock defaults so they are skipped gracefully.
        """
        result = get_watchlist_symbols()
        assert isinstance(result, list)
        # Only the three symbols present in the mock defaults are returned
        assert len(result) == 3
        names = {e["name"] for e in result}
        assert names == {"EURUSD", "GBPUSD", "XAUUSD"}

    def test_get_watchlist_symbols_partial(self) -> None:
        """⚠️  Edge case: some watchlist symbols not found → skipped gracefully."""
        # Override the watchlist: only one valid symbol
        settings = MagicMock()
        settings.symbols_suffixes = ["", ".m", ".c", ".z", ".r"]
        settings.symbols_watchlist = [
            "EURUSD",
            "NOTREAL1",
            "NOTREAL2",
        ]
        # Re-patch
        import mt5_exness.market.symbols as sym_mod

        sym_mod.get_settings = lambda: settings  # type: ignore[method-assign]

        result = get_watchlist_symbols()
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["name"] == "EURUSD"


# ===================================================================
# Symbols — select_symbol
# ===================================================================


class TestSelectSymbol:
    """Tests for ``select_symbol()``."""

    def test_select_symbol(self) -> None:
        """✅ Positive: enable and disable a symbol."""
        result_enable = select_symbol("EURUSD", enable=True)
        assert result_enable is True

        result_disable = select_symbol("EURUSD", enable=False)
        assert result_disable is True

    def test_select_symbol_failure(self) -> None:
        """❌ Negative: ``symbol_select`` returns ``False`` → function returns ``False``."""
        mt5_mock.configure(symbol_select=False)
        result = select_symbol("EURUSD")
        assert result is False


# ===================================================================
# Rates — get_rates
# ===================================================================


class TestGetRates:
    """Tests for ``get_rates()``."""

    RATE_KEYS = {"time", "open", "high", "low", "close",
                 "tick_volume", "spread", "real_volume"}

    def test_get_rates(self) -> None:
        """✅ Positive: returns a list of rate dicts with correct keys."""
        result = get_rates("EURUSD")
        assert isinstance(result, list)
        assert len(result) > 0

        for entry in result:
            assert set(entry.keys()) == self.RATE_KEYS
            assert isinstance(entry["time"], str)  # ISO string
            assert isinstance(entry["open"], float)
            assert isinstance(entry["high"], float)
            assert isinstance(entry["low"], float)
            assert isinstance(entry["close"], float)
            assert isinstance(entry["tick_volume"], int)
            assert isinstance(entry["spread"], int)
            assert isinstance(entry["real_volume"], int)

    def test_get_rates_default_timeframe(self) -> None:
        """✅ Positive: uses H1 (60) by default.

        Spies on ``copy_rates_from_pos`` to verify the timeframe argument.
        """
        mt5_mock.reset()
        original = mt5_mock.copy_rates_from_pos

        with patch(
            "mt5_exness.market.rates.mt5.copy_rates_from_pos"
        ) as spy:
            spy.side_effect = original

            result = get_rates("EURUSD")

            assert len(result) > 0
            spy.assert_called_with("EURUSD", 60, 0, 100)

    def test_get_rates_with_count(self) -> None:
        """✅ Positive: returns the requested number of candles."""
        result = get_rates("EURUSD", Timeframe.H1, count=10)
        assert len(result) == 10

        result = get_rates("EURUSD", Timeframe.H1, count=3)
        assert len(result) == 3

    def test_get_rates_failure(self) -> None:
        """❌ Negative: ``copy_rates_from_pos`` returns ``None`` → raises ``MarketDataError``."""
        mt5_mock.configure(initialize=False)
        with pytest.raises(MarketDataError) as excinfo:
            get_rates("EURUSD")
        assert "Failed to get rates" in str(excinfo.value)

    def test_get_rates_with_timeframe_enum(self) -> None:
        """✅ Positive: ``Timeframe`` enum values are accepted."""
        result_m1 = get_rates("EURUSD", Timeframe.M1, count=5)
        assert len(result_m1) == 5

        result_d1 = get_rates("EURUSD", Timeframe.D1, count=5)
        assert len(result_d1) == 5

    def test_get_rates_empty(self) -> None:
        """⚠️  Edge case: zero candles returned → empty list."""
        mt5_mock.configure(copy_rates_from_pos=())
        result = get_rates("EURUSD")
        assert result == []


# ===================================================================
# Rates — get_rates_range
# ===================================================================


class TestGetRatesRange:
    """Tests for ``get_rates_range()``."""

    def test_get_rates_range(self) -> None:
        """✅ Positive: returns rates within a specified date range."""
        date_from = datetime.now() - timedelta(days=10)
        date_to = datetime.now()

        result = get_rates_range(
            "EURUSD", Timeframe.H1, date_from=date_from, date_to=date_to
        )
        assert isinstance(result, list)
        assert len(result) > 0
        assert "time" in result[0]

    def test_get_rates_range_default_dates(self) -> None:
        """✅ Positive: calling without dates uses 30-day default."""
        result = get_rates_range("EURUSD", Timeframe.H1)
        assert isinstance(result, list)
        assert len(result) > 0

    def test_get_rates_range_failure(self) -> None:
        """❌ Negative: ``copy_rates_range`` returns ``None`` → raises ``MarketDataError``."""
        mt5_mock.configure(initialize=False)
        with pytest.raises(MarketDataError) as excinfo:
            get_rates_range("EURUSD")
        assert "Failed to get rates range" in str(excinfo.value)

    def test_get_rates_range_empty(self) -> None:
        """⚠️  Edge case: range returns no data → empty list."""
        mt5_mock.configure(copy_rates_range=())
        result = get_rates_range("EURUSD")
        assert result == []


# ===================================================================
# Rates — get_rates_since
# ===================================================================


class TestGetRatesSince:
    """Tests for ``get_rates_since()``."""

    def test_get_rates_since(self) -> None:
        """✅ Positive: returns rates from a specific position."""
        result = get_rates_since(
            "EURUSD", Timeframe.H1, from_pos=5, count=10
        )
        assert isinstance(result, list)
        assert len(result) == 10

    def test_get_rates_since_defaults(self) -> None:
        """✅ Positive: uses defaults (from_pos=0, count=100)."""
        result = get_rates_since("EURUSD")
        assert len(result) == 100

    def test_get_rates_since_failure(self) -> None:
        """❌ Negative: ``copy_rates_from_pos`` returns ``None`` → raises ``MarketDataError``."""
        mt5_mock.configure(initialize=False)
        with pytest.raises(MarketDataError) as excinfo:
            get_rates_since("EURUSD")
        assert "Failed to get rates" in str(excinfo.value)


# ===================================================================
# Ticks — get_tick
# ===================================================================


class TestGetTick:
    """Tests for ``get_tick()``."""

    TICK_KEYS = {"time", "bid", "ask", "last", "volume",
                 "time_msc", "flags", "volume_real"}

    def test_get_tick(self) -> None:
        """✅ Positive: returns a tick dict with correct keys."""
        result = get_tick("EURUSD")
        assert result is not None
        assert set(result.keys()) == self.TICK_KEYS

        # Types
        assert isinstance(result["time"], str)
        assert isinstance(result["bid"], float)
        assert isinstance(result["ask"], float)
        assert isinstance(result["last"], float)
        assert isinstance(result["volume"], float)
        assert isinstance(result["time_msc"], str)
        assert isinstance(result["flags"], int)
        assert isinstance(result["volume_real"], float)

        # Values for the default EURUSD tick
        assert result["bid"] == 1.10500
        assert result["ask"] == 1.10510

    def test_get_tick_not_found(self) -> None:
        """❌ Negative: symbol not found returns ``None``.

        We simulate a disconnected terminal so that ``symbol_info_tick``
        returns ``None``.
        """
        mt5_mock.configure(initialize=False)
        result = get_tick("NONEXISTENT")
        assert result is None

    def test_tick_zero_values(self) -> None:
        """⚠️  Edge case: tick with all-zero values produces a valid dict."""
        zero_tick = mt5_mock.Tick(
            time=0,
            bid=0.0,
            ask=0.0,
            last=0.0,
            volume=0,
            time_msc=0,
            flags=0,
            volume_real=0.0,
        )
        mt5_mock.configure(symbol_info_tick=zero_tick)

        result = get_tick("EURUSD")
        assert result is not None
        assert result["bid"] == 0.0
        assert result["ask"] == 0.0
        assert result["last"] == 0.0
        assert result["volume"] == 0.0
        assert result["flags"] == 0
        assert result["volume_real"] == 0.0

    def test_get_tick_different_symbols(self) -> None:
        """✅ Positive: returns correct bid/ask per symbol."""
        eurusd = get_tick("EURUSD")
        gbpusd = get_tick("GBPUSD")
        xauusd = get_tick("XAUUSD")

        assert eurusd is not None
        assert gbpusd is not None
        assert xauusd is not None

        # Each has the expected bid from the mock defaults
        assert eurusd["bid"] == 1.10500
        assert gbpusd["bid"] == 1.26500
        assert xauusd["bid"] == 1985.50


# ===================================================================
# Ticks — get_ticks_from
# ===================================================================


class TestGetTicksFrom:
    """Tests for ``get_ticks_from()``."""

    def test_get_ticks_from(self) -> None:
        """✅ Positive: returns tick list from a specific date."""
        date_from = datetime.now() - timedelta(hours=6)
        result = get_ticks_from("EURUSD", date_from=date_from, count=50)
        assert isinstance(result, list)
        assert len(result) == 50

        for entry in result:
            assert "time" in entry
            assert "bid" in entry
            assert "ask" in entry

    def test_get_ticks_from_default_date(self) -> None:
        """✅ Positive: calling without date uses 1-hour default."""
        result = get_ticks_from("EURUSD", count=10)
        assert isinstance(result, list)
        assert len(result) == 10

    def test_get_ticks_from_failure(self) -> None:
        """❌ Negative: ``copy_ticks_from`` returns ``None`` → raises ``MarketDataError``."""
        mt5_mock.configure(initialize=False)
        with pytest.raises(MarketDataError) as excinfo:
            get_ticks_from("EURUSD")
        assert "Failed to get ticks" in str(excinfo.value)

    def test_get_ticks_from_empty(self) -> None:
        """⚠️  Edge case: zero ticks returned → empty list."""
        mt5_mock.configure(copy_ticks_from=())
        result = get_ticks_from("EURUSD", count=10)
        assert result == []


# ===================================================================
# Ticks — get_ticks_range
# ===================================================================


class TestGetTicksRange:
    """Tests for ``get_ticks_range()``."""

    def test_get_ticks_range(self) -> None:
        """✅ Positive: returns ticks within a date range."""
        date_from = datetime.now() - timedelta(hours=6)
        date_to = datetime.now()

        result = get_ticks_range(
            "EURUSD", date_from=date_from, date_to=date_to
        )
        assert isinstance(result, list)
        assert len(result) > 0
        assert "time" in result[0]

    def test_get_ticks_range_default_dates(self) -> None:
        """✅ Positive: calling without dates uses 1-hour default."""
        result = get_ticks_range("EURUSD")
        assert isinstance(result, list)
        assert len(result) > 0

    def test_get_ticks_range_failure(self) -> None:
        """❌ Negative: ``copy_ticks_range`` returns ``None`` → raises ``MarketDataError``."""
        mt5_mock.configure(initialize=False)
        with pytest.raises(MarketDataError) as excinfo:
            get_ticks_range("EURUSD")
        assert "Failed to get ticks range" in str(excinfo.value)

    def test_get_ticks_range_empty(self) -> None:
        """⚠️  Edge case: range returns no data → empty list."""
        mt5_mock.configure(copy_ticks_range=())
        result = get_ticks_range("EURUSD")
        assert result == []


# ===================================================================
# Serializers — _symbol_info_to_dict
# ===================================================================


class TestSymbolInfoToDict:
    """Tests for ``_symbol_info_to_dict()``."""

    def test_symbol_info_to_dict_all_keys(self) -> None:
        """✅ Positive: all expected keys are present in the output dict."""
        info = mt5_mock.SymbolInfo(
            name="TEST",
            description="Test symbol",
            path="TEST",
            currency_base="USD",
            currency_profit="USD",
            currency_margin="USD",
            digits=5,
            point=0.00001,
            trade_mode=mt5_mock.SYMBOL_TRADE_MODE_FULL,
            spread=10,
            spread_float=False,
            contract_size=100000.0,
            trade_calc_mode=0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            margin_initial=0.0,
            margin_maintenance=0.0,
            bid=1.10500,
            ask=1.10510,
            high=1.10650,
            low=1.10350,
            volume=1234567,
            time=1700000000,
            expiration_time=0,
            swap_long=-3.5,
            swap_short=1.2,
            swap_mode=0,
            swap_rollover3days=3,
            margin_hedged=0.0,
            price_change=0.0,
            order_gtc_mode=0,
            order_mode=3,
            fill_mode=1,
            starting=0,
            start_time=0,
            expiration=0,
            trade_tick_value=1.0,
            trade_tick_value_profit=1.0,
            trade_accrued_interest=0.0,
            trade_face_value=0.0,
            trade_liquidity_rate=0.0,
            volume_limit=0,
            stops_level=0,
            freeze_level=0,
        )

        result = _symbol_info_to_dict(info)

        # Verify specific values
        assert result["name"] == "TEST"
        assert result["description"] == "Test symbol"
        assert result["digits"] == 5
        assert result["point"] == 0.00001
        assert result["bid"] == 1.10500
        assert result["ask"] == 1.10510
        assert result["spread"] == 10
        assert result["contract_size"] == 100000.0

        # Time fields should be ISO strings
        assert isinstance(result["time"], str)
        assert "T" in result["time"]

    def test_symbol_info_to_dict_none(self) -> None:
        """⚠️  Edge case: ``None`` input returns empty dict."""
        assert _symbol_info_to_dict(None) == {}


# ===================================================================
# Serializers — _rate_to_dict
# ===================================================================


class TestRateToDict:
    """Tests for ``_rate_to_dict()``."""

    RATE_KEYS = {"time", "open", "high", "low", "close",
                 "tick_volume", "spread", "real_volume"}

    def test_rate_to_dict_all_keys(self) -> None:
        """✅ Positive: all expected keys, time is an ISO string."""
        rate = mt5_mock.Rate(
            time=1700000000,
            open=1.10500,
            high=1.10650,
            low=1.10350,
            close=1.10510,
            tick_volume=1234,
            spread=10,
            real_volume=5678,
        )

        result = _rate_to_dict(rate)
        assert set(result.keys()) == self.RATE_KEYS

        assert result["open"] == 1.10500
        assert result["high"] == 1.10650
        assert result["low"] == 1.10350
        assert result["close"] == 1.10510
        assert result["tick_volume"] == 1234
        assert result["spread"] == 10
        assert result["real_volume"] == 5678

        # Time must be ISO formatted string
        assert isinstance(result["time"], str)
        assert "T" in result["time"]

    def test_rate_to_dict_none(self) -> None:
        """⚠️  Edge case: ``None`` input returns empty dict."""
        assert _rate_to_dict(None) == {}


# ===================================================================
# Serializers — _tick_to_dict
# ===================================================================


class TestTickToDict:
    """Tests for ``_tick_to_dict()``."""

    TICK_KEYS = {"time", "bid", "ask", "last", "volume",
                 "time_msc", "flags", "volume_real"}

    def test_tick_to_dict_all_keys(self) -> None:
        """✅ Positive: all expected keys, time is an ISO string."""
        tick = mt5_mock.Tick(
            time=1700000000,
            bid=1.10500,
            ask=1.10510,
            last=0.0,
            volume=0,
            time_msc=1700000000000,
            flags=130,
            volume_real=0.0,
        )

        result = _tick_to_dict(tick)
        assert set(result.keys()) == self.TICK_KEYS

        assert result["bid"] == 1.10500
        assert result["ask"] == 1.10510
        assert result["last"] == 0.0
        assert result["volume"] == 0.0
        assert result["flags"] == 130
        assert result["volume_real"] == 0.0

        # Both time fields must be ISO strings
        assert isinstance(result["time"], str)
        assert "T" in result["time"]
        assert isinstance(result["time_msc"], str)
        assert "T" in result["time_msc"]

    def test_tick_to_dict_none(self) -> None:
        """⚠️  Edge case: ``None`` input returns empty dict."""
        assert _tick_to_dict(None) == {}


# ===================================================================
# Serializers — timestamp conversion
# ===================================================================


class TestTimestampConversion:
    """Tests for ``_ts_to_iso()`` and numpy type handling."""

    def test_timestamp_conversion_numpy_int64(self) -> None:
        """✅ Positive: ``numpy.int64`` timestamps convert to ISO strings."""
        ts = np.int64(1700000000)
        result = _ts_to_iso(ts)
        assert isinstance(result, str)
        assert "T" in result
        # Verify the extracted integer value matches
        expected = datetime.fromtimestamp(1700000000).isoformat()
        assert result == expected

    def test_timestamp_conversion_numpy_float64(self) -> None:
        """✅ Positive: ``numpy.float64`` timestamps convert to ISO strings."""
        ts = np.float64(1700000000.0)
        result = _ts_to_iso(ts)
        assert isinstance(result, str)
        assert "T" in result

    def test_timestamp_conversion_regular_int(self) -> None:
        """✅ Positive: plain ``int`` timestamps convert to ISO strings."""
        result = _ts_to_iso(1700000000)
        assert isinstance(result, str)
        assert "T" in result

    def test_timestamp_conversion_datetime(self) -> None:
        """✅ Positive: ``datetime`` objects convert to ISO strings."""
        dt = datetime.fromtimestamp(1700000000)
        result = _ts_to_iso(dt)
        assert isinstance(result, str)
        assert result == dt.isoformat()

    def test_timestamp_conversion_none(self) -> None:
        """⚠️  Edge case: ``None`` is not a valid timestamp → returns ``"None"``."""
        result = _ts_to_iso(None)
        assert isinstance(result, str)

    def test_rate_with_numpy_timestamp(self) -> None:
        """✅ Positive: rate dict conversion works with numpy timestamps."""
        # Simulate what MT5 would return (numpy.int64 time)
        rate = mt5_mock.Rate(
            time=np.int64(1700000000),
            open=1.10500,
            high=1.10650,
            low=1.10350,
            close=1.10510,
            tick_volume=1234,
            spread=10,
            real_volume=5678,
        )
        result = _rate_to_dict(rate)
        assert isinstance(result["time"], str)
        assert "T" in result["time"]

    def test_tick_with_numpy_timestamp(self) -> None:
        """✅ Positive: tick dict conversion works with numpy timestamps."""
        tick = mt5_mock.Tick(
            time=np.int64(1700000000),
            bid=np.float64(1.10500),
            ask=np.float64(1.10510),
            last=np.float64(0.0),
            volume=np.int64(0),
            time_msc=np.int64(1700000000000),
            flags=np.int64(130),
            volume_real=np.float64(0.0),
        )
        result = _tick_to_dict(tick)
        assert isinstance(result["time"], str)
        assert isinstance(result["bid"], float)
        assert result["bid"] == 1.10500
        assert isinstance(result["flags"], int)
        assert result["flags"] == 130


# ===================================================================
# Integration-style smoke tests
# ===================================================================


class TestMarketIntegration:
    """Quick integration checks that chain multiple operations together."""

    def test_get_symbols_then_rates(self) -> None:
        """✅ Positive: fetch all symbols, then get rates for the first one."""
        symbols = get_symbols()
        assert len(symbols) > 0

        first_symbol = symbols[0]["name"]
        rates = get_rates(first_symbol, count=5)
        assert len(rates) == 5

    def test_get_symbol_then_tick(self) -> None:
        """✅ Positive: fetch symbol info, then get tick."""
        info = get_symbol_info("EURUSD")
        assert info is not None

        tick = get_tick("EURUSD")
        assert tick is not None
        # The bid from the tick should match the symbol info bid
        assert tick["bid"] == info["bid"]
        assert tick["ask"] == info["ask"]

    def test_watchlist_with_missing_symbols(self) -> None:
        """✅ Positive: watchlist with missing symbols returns partial results."""
        settings = MagicMock()
        settings.symbols_suffixes = ["", ".m", ".c"]
        settings.symbols_watchlist = [
            "EURUSD",
            "GBPUSD",
            "XAUUSD",
            "DOES_NOT_EXIST",
        ]

        import mt5_exness.market.symbols as sym_mod

        sym_mod.get_settings = lambda: settings  # type: ignore[method-assign]

        result = get_watchlist_symbols()
        # Should return 3 symbols, skipping the unknown one
        assert len(result) == 3
        names = {e["name"] for e in result}
        assert "EURUSD" in names
        assert "DOES_NOT_EXIST" not in names
