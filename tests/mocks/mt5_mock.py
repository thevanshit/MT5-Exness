"""Mock MetaTrader5 module for testing MT5-Exness trading automation.

This module simulates the real ``MetaTrader5`` Python package's API surface
so that the existing codebase can use it as a drop-in replacement via
``sys.modules`` patching.

Usage::

    import sys
    import tests.mocks.mt5_mock as mt5_mock
    sys.modules['MetaTrader5'] = mt5_mock

    # Inside your test:
    mt5_mock.reset()
    mt5_mock.configure(returns={'initialize': False})  # Simulate init failure

It provides named tuples matching MT5's return types, a state management
system for configuring return values, and sensible default test data.
"""

from __future__ import annotations

import time
from collections import namedtuple
from typing import Any

# ═══════════════════════════════════════════════════════════════════════
# Named Tuples — matching MetaTrader5's return type structures
# ═══════════════════════════════════════════════════════════════════════

# Sentinel used internally to distinguish "not configured" from "configured to None"
_UNSET: Any = object()

AccountInfo = namedtuple(
    "AccountInfo",
    [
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
    ],
)

TerminalInfo = namedtuple(
    "TerminalInfo",
    [
        "name",
        "company",
        "server",
        "path",
        "data_path",
        "maxbars",
        "language",
        "build",
        "community_account",
        "trade_allowed",
        "dlls_allowed",
        "connected",
    ],
)

SymbolInfo = namedtuple(
    "SymbolInfo",
    [
        "name",
        "description",
        "path",
        "currency_base",
        "currency_profit",
        "currency_margin",
        "digits",
        "point",
        "trade_mode",
        "spread",
        "spread_float",
        "contract_size",
        "trade_calc_mode",
        "volume_min",
        "volume_max",
        "volume_step",
        "margin_initial",
        "margin_maintenance",
        "bid",
        "ask",
        "high",
        "low",
        "volume",
        "time",
        "expiration_time",
        "swap_long",
        "swap_short",
        "swap_mode",
        "swap_rollover3days",
        "margin_hedged",
        "price_change",
        "order_gtc_mode",
        "order_mode",
        "fill_mode",
        "starting",
        "start_time",
        "expiration",
        "trade_tick_value",
        "trade_tick_value_profit",
        "trade_accrued_interest",
        "trade_face_value",
        "trade_liquidity_rate",
        "volume_limit",
        "stops_level",
        "freeze_level",
    ],
)

Tick = namedtuple(
    "Tick",
    [
        "time",
        "bid",
        "ask",
        "last",
        "volume",
        "time_msc",
        "flags",
        "volume_real",
    ],
)

Rate = namedtuple(
    "Rate",
    [
        "time",
        "open",
        "high",
        "low",
        "close",
        "tick_volume",
        "spread",
        "real_volume",
    ],
)

Position = namedtuple(
    "Position",
    [
        "ticket",
        "symbol",
        "magic",
        "identifier",
        "time",
        "time_msc",
        "time_update",
        "time_update_msc",
        "type",
        "volume",
        "price_open",
        "sl",
        "tp",
        "price_current",
        "commission",
        "swap",
        "profit",
        "comment",
        "external_id",
    ],
)

Order = namedtuple(
    "Order",
    [
        "ticket",
        "symbol",
        "magic",
        "identifier",
        "time_setup",
        "time_setup_msc",
        "time_done",
        "time_done_msc",
        "time_expiration",
        "type",
        "state",
        "volume_initial",
        "volume_current",
        "price_open",
        "sl",
        "tp",
        "price_stop_limit",
        "commission",
        "swap",
        "profit",
        "comment",
        "external_id",
    ],
)

Deal = namedtuple(
    "Deal",
    [
        "ticket",
        "order",
        "symbol",
        "magic",
        "type",
        "entry",
        "reason",
        "time",
        "time_msc",
        "volume",
        "price",
        "commission",
        "swap",
        "profit",
        "fee",
        "comment",
        "external_id",
    ],
)

OrderSendResult = namedtuple(
    "OrderSendResult",
    [
        "retcode",
        "deal",
        "order",
        "volume",
        "price",
        "bid",
        "ask",
        "comment",
        "request_id",
        "retcode_external",
    ],
)


# ═══════════════════════════════════════════════════════════════════════
# MT5 Constants — matches the real MetaTrader5 package constants
# ═══════════════════════════════════════════════════════════════════════

# Order types
ORDER_TYPE_BUY = 0
ORDER_TYPE_SELL = 1
ORDER_TYPE_BUY_LIMIT = 2
ORDER_TYPE_SELL_LIMIT = 3
ORDER_TYPE_BUY_STOP = 4
ORDER_TYPE_SELL_STOP = 5

# Trade actions
TRADE_ACTION_DEAL = 1
TRADE_ACTION_PENDING = 5
TRADE_ACTION_SLTP = 6
TRADE_ACTION_MODIFY = 7
TRADE_ACTION_REMOVE = 8

# Order time types
ORDER_TIME_GTC = 0
ORDER_TIME_DAY = 1
ORDER_TIME_SPECIFIED = 2

# Order filling types
ORDER_FILLING_FOK = 0
ORDER_FILLING_IOC = 1
ORDER_FILLING_RETURN = 2

# Trade return codes
TRADE_RETCODE_DONE = 10009

# Timeframes
TIMEFRAME_M1 = 1
TIMEFRAME_M5 = 5
TIMEFRAME_M15 = 15
TIMEFRAME_M30 = 30
TIMEFRAME_H1 = 60
TIMEFRAME_H4 = 240
TIMEFRAME_D1 = 1440
TIMEFRAME_W1 = 10080
TIMEFRAME_MN1 = 43200

# Symbol trade modes
SYMBOL_TRADE_MODE_DISABLED = 0
SYMBOL_TRADE_MODE_LONGONLY = 1
SYMBOL_TRADE_MODE_SHORTONLY = 2
SYMBOL_TRADE_MODE_FULL = 3

# Symbol filling modes
SYMBOL_FILLING_FOK = 0
SYMBOL_FILLING_IOC = 1
SYMBOL_FILLING_RETURN = 2


# ═══════════════════════════════════════════════════════════════════════
# Default Test Data
# ═══════════════════════════════════════════════════════════════════════

def _default_account_info() -> AccountInfo:
    """Return sensible default account info for testing."""
    return AccountInfo(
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


def _default_terminal_info() -> TerminalInfo:
    """Return sensible default terminal info for testing."""
    return TerminalInfo(
        name="MetaTrader 5",
        company="Exness",
        server="Exness-MT5Trial",
        path="/Applications/MT5/terminal64.exe",
        data_path="/Users/test/Library/Application Support/MetaQuotes/Terminal",
        maxbars=5000,
        language="English",
        build=4000,
        community_account=True,
        trade_allowed=True,
        dlls_allowed=False,
        connected=True,
    )


def _default_symbols() -> tuple[SymbolInfo, ...]:
    """Return default symbol set for testing.

    Provides EURUSD, GBPUSD, and XAUUSD with realistic bid/ask prices.
    """
    now = int(time.time())
    return (
        SymbolInfo(
            name="EURUSD",
            description="Euro vs US Dollar",
            path="EURUSD",
            currency_base="EUR",
            currency_profit="USD",
            currency_margin="USD",
            digits=5,
            point=0.00001,
            trade_mode=SYMBOL_TRADE_MODE_FULL,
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
            time=now,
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
        ),
        SymbolInfo(
            name="GBPUSD",
            description="Great Britain Pound vs US Dollar",
            path="GBPUSD",
            currency_base="GBP",
            currency_profit="USD",
            currency_margin="USD",
            digits=5,
            point=0.00001,
            trade_mode=SYMBOL_TRADE_MODE_FULL,
            spread=12,
            spread_float=False,
            contract_size=100000.0,
            trade_calc_mode=0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            margin_initial=0.0,
            margin_maintenance=0.0,
            bid=1.26500,
            ask=1.26512,
            high=1.26700,
            low=1.26300,
            volume=987654,
            time=now,
            expiration_time=0,
            swap_long=-2.8,
            swap_short=0.9,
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
        ),
        SymbolInfo(
            name="XAUUSD",
            description="Gold vs US Dollar",
            path="XAUUSD",
            currency_base="XAU",
            currency_profit="USD",
            currency_margin="USD",
            digits=2,
            point=0.01,
            trade_mode=SYMBOL_TRADE_MODE_FULL,
            spread=50,
            spread_float=True,
            contract_size=100.0,
            trade_calc_mode=0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            margin_initial=0.0,
            margin_maintenance=0.0,
            bid=1985.50,
            ask=1986.00,
            high=1990.00,
            low=1980.00,
            volume=543210,
            time=now,
            expiration_time=0,
            swap_long=-15.0,
            swap_short=5.0,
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
            trade_tick_value=0.1,
            trade_tick_value_profit=0.1,
            trade_accrued_interest=0.0,
            trade_face_value=0.0,
            trade_liquidity_rate=0.0,
            volume_limit=0,
            stops_level=0,
            freeze_level=0,
        ),
    )


def _default_tick(symbol_name: str = "EURUSD") -> Tick:
    """Return a default tick for the given symbol."""
    now = int(time.time())
    now_msc = now * 1000
    if symbol_name == "XAUUSD":
        return Tick(
            time=now, bid=1985.50, ask=1986.00, last=0.0, volume=0,
            time_msc=now_msc, flags=130, volume_real=0.0,
        )
    elif symbol_name == "GBPUSD":
        return Tick(
            time=now, bid=1.26500, ask=1.26512, last=0.0, volume=0,
            time_msc=now_msc, flags=130, volume_real=0.0,
        )
    else:
        return Tick(
            time=now, bid=1.10500, ask=1.10510, last=0.0, volume=0,
            time_msc=now_msc, flags=130, volume_real=0.0,
        )


def _default_rates(symbol_name: str = "EURUSD", count: int = 100) -> tuple[Rate, ...]:
    """Return default rate data for testing."""
    now = int(time.time())
    base_bid = 1.10500 if symbol_name == "EURUSD" else 1.26500
    rates: list[Rate] = []
    for i in range(count):
        t = now - (count - i) * 60
        open_p = base_bid + (i * 0.0001)
        high_p = open_p + 0.0003
        low_p = open_p - 0.0002
        close_p = open_p + 0.0001
        rates.append(Rate(
            time=t, open=open_p, high=high_p, low=low_p, close=close_p,
            tick_volume=100 + i, spread=10, real_volume=1000 + i,
        ))
    return tuple(rates)


def _default_ticks(symbol_name: str = "EURUSD", count: int = 100) -> tuple[Tick, ...]:
    """Return default tick data for testing."""
    now = int(time.time())
    base_bid = 1.10500 if symbol_name == "EURUSD" else 1.26500
    ticks: list[Tick] = []
    for i in range(count):
        t = now - (count - i)
        bid = base_bid + (i * 0.00005)
        ask = bid + 0.0001
        ticks.append(Tick(
            time=t, bid=bid, ask=ask, last=0.0, volume=0,
            time_msc=t * 1000, flags=130, volume_real=0.0,
        ))
    return tuple(ticks)


def _default_order_send_result() -> OrderSendResult:
    """Return a default successful trade result."""
    return OrderSendResult(
        retcode=TRADE_RETCODE_DONE,
        deal=500000001,
        order=550000001,
        volume=0.1,
        price=1.10500,
        bid=1.10500,
        ask=1.10510,
        comment="Request executed",
        request_id=1,
        retcode_external=0,
    )


# ═══════════════════════════════════════════════════════════════════════
# Internal State
# ═══════════════════════════════════════════════════════════════════════

class _MockState:
    """Internal state container for the mock MT5 module.

    Tracks initialization status, custom return value overrides, simulated
    error state, and mutable collections for positions/orders/history.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Restore all internal state to defaults."""
        self._initialized = True
        self._logged_in = True
        self._last_error: tuple[int, str] | None = None
        self._selected_symbols: set[str] = {"EURUSD", "GBPUSD", "XAUUSD"}

        # Custom return value overrides — dict of function_name -> return_value
        self._returns: dict[str, Any] = {}

        # Mutable collections for simulating stateful MT5 operations
        self.positions: list[Position] = []
        self.orders: list[Order] = []
        self.history_deals: list[Deal] = []
        self.history_orders: list[Order] = []

        # Auto-incrementing ticket counter
        self._next_ticket = 550000001
        self._next_deal = 500000001

    @property
    def initialized(self) -> bool:
        return self._returns.get("initialize", True) and self._initialized

    @initialized.setter
    def initialized(self, value: bool) -> None:
        self._initialized = value

    @property
    def logged_in(self) -> bool:
        return self._returns.get("login", True) and self._logged_in

    @logged_in.setter
    def logged_in(self, value: bool) -> None:
        self._logged_in = value

    def set_return(self, func_name: str, value: Any) -> None:
        """Set a custom return value for a specific function."""
        self._returns[func_name] = value

    def get_return(self, func_name: str) -> Any:
        """Get the custom return value for a function, if set.

        Returns the configured value (which may be ``None``), or the
        ``_UNSET`` sentinel if no override has been registered.  Callers
        should check ``is not _UNSET`` rather than ``is not None``.
        """
        return self._returns.get(func_name, _UNSET)

    def clear_returns(self) -> None:
        """Clear all custom return value overrides."""
        self._returns.clear()

    def set_error(self, code: int = 1, message: str = "Simulated error") -> None:
        """Set a simulated last error."""
        self._last_error = (code, message)

    def clear_error(self) -> None:
        """Clear the simulated last error."""
        self._last_error = None

    def next_ticket(self) -> int:
        """Generate and return the next ticket number."""
        ticket = self._next_ticket
        self._next_ticket += 1
        return ticket

    def next_deal(self) -> int:
        """Generate and return the next deal number."""
        deal = self._next_deal
        self._next_deal += 1
        return deal


_state = _MockState()


# ═══════════════════════════════════════════════════════════════════════
# Public State Management API
# ═══════════════════════════════════════════════════════════════════════

def reset() -> None:
    """Reset the mock to its default state.

    Call this between tests to clear all custom return values, simulated
    errors, and mutable collections.
    """
    _state.reset()


def configure(returns: dict[str, Any] | None = None, **kwargs: Any) -> None:
    """Configure custom return values for mock functions.

    Args:
        returns: Dict mapping function names to return values.
        **kwargs: Alternative way to pass function_name=return_value pairs.

    Example::

        mt5_mock.configure(returns={'initialize': False})
        mt5_mock.configure(initialize=False, account_info=None)
    """
    if returns:
        for func_name, value in returns.items():
            _state.set_return(func_name, value)
    for func_name, value in kwargs.items():
        _state.set_return(func_name, value)


# ═══════════════════════════════════════════════════════════════════════
# Mock Functions — matching MetaTrader5 API signatures
# ═══════════════════════════════════════════════════════════════════════

def initialize(
    path: str | None = None,
    login: int | None = None,
    password: str | None = None,
    server: str | None = None,
    timeout: int | None = None,
) -> bool:
    """Establish a connection with the MetaTrader 5 terminal.

    Returns ``True`` on success, ``False`` on failure.

    In the mock, this always succeeds unless configured otherwise via
    ``configure(initialize=False)``.
    """
    custom = _state.get_return("initialize")
    if custom is not _UNSET:
        if not custom:
            _state.set_error(1, "Initialize failed")
        return bool(custom)
    _state.initialized = True
    _state.clear_error()
    return True


def login(
    login: int | None = None,
    password: str | None = None,
    server: str | None = None,
    timeout: int | None = None,
) -> bool:
    """Connect to a trading account using specified parameters.

    Returns ``True`` on success, ``False`` on failure.

    When configured via ``configure(login=False)``, the error code
    preserved from any prior ``set_error()`` call; if none was set,
    defaults to code 2 (auth error).
    """
    custom = _state.get_return("login")
    if custom is not _UNSET:
        if not custom:
            # Preserve existing error if set, otherwise default to auth error
            if _state._last_error is None:
                _state.set_error(2, "Login failed")
        return bool(custom)
    _state.logged_in = True
    _state.clear_error()
    return True


def shutdown() -> None:
    """Close the previously established connection to the MetaTrader 5 terminal."""
    _state.initialized = False
    _state.logged_in = False
    _state.clear_error()


def last_error() -> tuple[int, str] | None:
    """Return data on the last error as ``(code, description)`` or ``None``."""
    return _state._last_error


def version() -> tuple[int, int, str]:
    """Return the MetaTrader 5 terminal version.

    Returns:
        Tuple of ``(build, revision, date_string)``.
    """
    return (500, 4000, "1 Jan 2026")


def account_info() -> AccountInfo | None:
    """Get info on the current trading account.

    Returns:
        :class:`AccountInfo` named tuple, or ``None`` if not connected.
    """
    custom = _state.get_return("account_info")
    if custom is not _UNSET:
        return custom
    if not _state.initialized or not _state.logged_in:
        _state.set_error(1, "Account not connected")
        return None
    _state.clear_error()
    return _default_account_info()


def terminal_info() -> TerminalInfo | None:
    """Get the connected MetaTrader 5 client terminal status and settings.

    Returns:
        :class:`TerminalInfo` named tuple, or ``None`` if not connected.
    """
    custom = _state.get_return("terminal_info")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_terminal_info()


def symbols_get() -> tuple[SymbolInfo, ...] | None:
    """Get all financial instruments from the MetaTrader 5 terminal.

    Returns:
        Tuple of :class:`SymbolInfo` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("symbols_get")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_symbols()


def symbol_info(name: str) -> SymbolInfo | None:
    """Get data on the specified financial instrument.

    Args:
        name: Symbol name (e.g., ``"EURUSD"``).

    Returns:
        :class:`SymbolInfo` named tuple, or ``None`` if not found.
    """
    custom = _state.get_return("symbol_info")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    symbols = _default_symbols()
    for sym in symbols:
        if sym.name == name:
            _state.clear_error()
            return sym

    # Check if the symbol matches with any suffix variant in the defaults
    base_name = name.split(".")[0] if "." in name else name
    for sym in symbols:
        if sym.name == base_name:
            _state.clear_error()
            return sym

    _state.set_error(1, f"Symbol {name} not found")
    return None


def symbol_info_tick(name: str) -> Tick | None:
    """Get the last tick for the specified financial instrument.

    Args:
        name: Symbol name.

    Returns:
        :class:`Tick` named tuple, or ``None`` if symbol not found.
    """
    custom = _state.get_return("symbol_info_tick")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_tick(name)


def symbol_select(name: str, enable: bool = True) -> bool:
    """Select a symbol in the MarketWatch window or remove a symbol.

    Args:
        name: Symbol name.
        enable: ``True`` to enable, ``False`` to disable.

    Returns:
        ``True`` if successful.
    """
    custom = _state.get_return("symbol_select")
    if custom is not _UNSET:
        return bool(custom)
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return False

    if enable:
        _state._selected_symbols.add(name)
    else:
        _state._selected_symbols.discard(name)

    _state.clear_error()
    return True


def copy_rates_from_pos(
    symbol: str,
    timeframe: int,
    start_pos: int,
    count: int,
) -> tuple[Rate, ...] | None:
    """Get bars from the MetaTrader 5 terminal starting from the specified index.

    Args:
        symbol: Symbol name.
        timeframe: Timeframe constant.
        start_pos: Starting position (0 = most recent).
        count: Number of bars to fetch.

    Returns:
        Tuple of :class:`Rate` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("copy_rates_from_pos")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_rates(symbol, count)


def copy_rates_range(
    symbol: str,
    timeframe: int,
    date_from: Any,
    date_to: Any,
) -> tuple[Rate, ...] | None:
    """Get bars in the specified date range from the MetaTrader 5 terminal.

    Args:
        symbol: Symbol name.
        timeframe: Timeframe constant.
        date_from: Start date (datetime or timestamp).
        date_to: End date (datetime or timestamp).

    Returns:
        Tuple of :class:`Rate` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("copy_rates_range")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_rates(symbol, 100)


def copy_ticks_from(
    symbol: str,
    date_from: Any,
    count: int,
) -> tuple[Tick, ...] | None:
    """Get ticks from the MetaTrader 5 terminal starting from the specified date.

    Args:
        symbol: Symbol name.
        date_from: Start date (datetime or timestamp).
        count: Maximum number of ticks.

    Returns:
        Tuple of :class:`Tick` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("copy_ticks_from")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_ticks(symbol, count)


def copy_ticks_range(
    symbol: str,
    date_from: Any,
    date_to: Any,
) -> tuple[Tick, ...] | None:
    """Get ticks for the specified date range from the MetaTrader 5 terminal.

    Args:
        symbol: Symbol name.
        date_from: Start date.
        date_to: End date.

    Returns:
        Tuple of :class:`Tick` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("copy_ticks_range")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None
    _state.clear_error()
    return _default_ticks(symbol, 100)


def positions_get(
    symbol: str | None = None,
    ticket: int | None = None,
) -> tuple[Position, ...] | None:
    """Get open positions with the ability to filter by symbol or ticket.

    Args:
        symbol: Optional symbol filter.
        ticket: Optional ticket filter.

    Returns:
        Tuple of :class:`Position` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("positions_get")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    positions = _state.positions
    if symbol:
        positions = [p for p in positions if p.symbol == symbol]
    if ticket is not None:
        positions = [p for p in positions if p.ticket == ticket]

    if not positions:
        return ()

    _state.clear_error()
    return tuple(positions)


def orders_get(
    symbol: str | None = None,
    ticket: int | None = None,
) -> tuple[Order, ...] | None:
    """Get active orders with the ability to filter by symbol or ticket.

    Args:
        symbol: Optional symbol filter.
        ticket: Optional ticket filter.

    Returns:
        Tuple of :class:`Order` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("orders_get")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    orders = _state.orders
    if symbol:
        orders = [o for o in orders if o.symbol == symbol]
    if ticket is not None:
        orders = [o for o in orders if o.ticket == ticket]

    if not orders:
        return ()

    _state.clear_error()
    return tuple(orders)


def history_deals_get(
    date_from: Any,
    date_to: Any,
) -> tuple[Deal, ...] | None:
    """Get deals from trading history within the specified interval.

    Args:
        date_from: Start date.
        date_to: End date.

    Returns:
        Tuple of :class:`Deal` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("history_deals_get")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    _state.clear_error()
    return tuple(_state.history_deals) if _state.history_deals else ()


def history_orders_get(
    date_from: Any,
    date_to: Any,
) -> tuple[Order, ...] | None:
    """Get orders from trading history within the specified interval.

    Args:
        date_from: Start date.
        date_to: End date.

    Returns:
        Tuple of historical :class:`Order` named tuples, or ``None`` on error.
    """
    custom = _state.get_return("history_orders_get")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    _state.clear_error()
    return tuple(_state.history_orders) if _state.history_orders else ()


def order_send(request: dict[str, Any]) -> OrderSendResult | None:
    """Send a request to perform a trading operation.

    Args:
        request: Trade request dictionary (MqlTradeRequest structure).

    Returns:
        :class:`OrderSendResult` named tuple, or ``None`` on error.

    The mock validates the basic structure of the request and can be
    configured to return errors via ``configure(order_send=None)`` or
    ``configure(order_send_result_retcode=10004)``.
    """
    custom = _state.get_return("order_send")
    if custom is not _UNSET:
        return custom

    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    if not isinstance(request, dict):
        _state.set_error(1, "Invalid request")
        return None

    # Check for mandatory fields
    if "action" not in request:
        _state.set_error(1, "Invalid request: missing action")
        return None

    # Allow tests to inject custom retcode
    custom_retcode = _state.get_return("order_send_retcode")

    result = OrderSendResult(
        retcode=custom_retcode if custom_retcode is not _UNSET else TRADE_RETCODE_DONE,
        deal=_state.next_deal(),
        order=_state.next_ticket(),
        volume=request.get("volume", 0.0),
        price=request.get("price", 0.0),
        bid=request.get("price", 0.0) if request.get("type") in (0, 2, 4) else 0.0,
        ask=request.get("price", 0.0) if request.get("type") in (1, 3, 5) else 0.0,
        comment="Request executed",
        request_id=1,
        retcode_external=0,
    )

    _state.clear_error()
    return result


def order_calc_margin(
    action: int,
    symbol: str,
    volume: float,
    price: float,
) -> float | None:
    """Return margin in the account currency to perform a specified trading operation.

    Args:
        action: Trade action type.
        symbol: Symbol name.
        volume: Volume in lots.
        price: Price.

    Returns:
        Margin value as float, or ``None`` on error.
    """
    custom = _state.get_return("order_calc_margin")
    if custom is not _UNSET:
        return custom
    if not _state.initialized:
        _state.set_error(1, "Terminal not connected")
        return None

    # Simplified margin calculation: 1 lot @ 100:1 leverage = 1000 USD base
    leverage = 100
    contract_size = 100000.0
    margin = (volume * contract_size * price) / leverage

    _state.clear_error()
    return margin


# ═══════════════════════════════════════════════════════════════════════
# Module-level metadata (matches real MetaTrader5 package)
# ═══════════════════════════════════════════════════════════════════════

__author__ = "MetaQuotes Software Corp."
__version__ = "5.0.5735"
__copyright__ = "Copyright 2000-2026, MetaQuotes Ltd."
