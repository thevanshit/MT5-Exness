"""Domain-specific exception hierarchy for MT5-Exness automation.

Provides a structured exception system with error codes,
MT5 return code mapping, and error handling utilities.
"""

from mt5_exness.exceptions.base import (
    MT5ExnessError,
    ConnectionError,
    AuthenticationError,
    TradingError,
    MarketDataError,
    ConfigError,
    ValidationError,
    ShutdownError,
)
from mt5_exness.exceptions.codes import (
    get_retcode_description,
    MT5_RETCODE_MAP,
    MT5_LAST_ERROR_DESCRIPTIONS,
)
from mt5_exness.exceptions.handlers import (
    safe_mt5_operation,
    MT5Operation,
    setup_signal_handlers,
)

__all__ = [
    "MT5ExnessError",
    "ConnectionError",
    "AuthenticationError",
    "TradingError",
    "MarketDataError",
    "ConfigError",
    "ValidationError",
    "ShutdownError",
    "get_retcode_description",
    "MT5_RETCODE_MAP",
    "MT5_LAST_ERROR_DESCRIPTIONS",
    "safe_mt5_operation",
    "MT5Operation",
    "setup_signal_handlers",
]
