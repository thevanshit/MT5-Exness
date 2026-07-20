"""Base exception hierarchy for MT5-Exness automation."""

from __future__ import annotations

from typing import Any


class MT5ExnessError(Exception):
    """Base exception for all MT5-Exness errors.

    Attributes:
        code: Machine-readable error code (e.g., 'MT5_CONN_001').
        message: Human-readable error description.
        details: Optional dictionary with additional error context.
        original: Original exception if wrapping another error.
    """

    def __init__(
        self,
        code: str = "MT5_UNKNOWN",
        message: str = "An unknown error occurred",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        self.code = code
        self.message = message
        self.details = details or {}
        self.original = original
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Serialize exception to JSON-compatible dict."""
        result: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }
        if self.original:
            result["original"] = str(self.original)
        return result

    def __str__(self) -> str:
        parts = [f"[{self.code}] {self.message}"]
        if self.details:
            parts.append(f"details={self.details}")
        return " | ".join(parts)


class ConnectionError(MT5ExnessError):
    """MT5 terminal connection or login failure."""

    def __init__(
        self,
        message: str = "Failed to connect to MT5 terminal",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_CONN_001",
            message=message,
            details=details,
            original=original,
        )


class AuthenticationError(MT5ExnessError):
    """MT5 login authentication failure."""

    def __init__(
        self,
        message: str = "MT5 authentication failed — check account number and password",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_AUTH_001",
            message=message,
            details=details,
            original=original,
        )


class TradingError(MT5ExnessError):
    """Order placement or trade execution failure."""

    def __init__(
        self,
        message: str = "Trade operation failed",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_TRADE_001",
            message=message,
            details=details,
            original=original,
        )


class MarketDataError(MT5ExnessError):
    """Market data retrieval failure."""

    def __init__(
        self,
        message: str = "Failed to retrieve market data",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_MDATA_001",
            message=message,
            details=details,
            original=original,
        )


class ConfigError(MT5ExnessError):
    """Configuration loading or validation failure."""

    def __init__(
        self,
        message: str = "Invalid or missing configuration",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_CFG_001",
            message=message,
            details=details,
            original=original,
        )


class ValidationError(MT5ExnessError):
    """Input validation failure for trade parameters."""

    def __init__(
        self,
        message: str = "Invalid trade parameters",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_VAL_001",
            message=message,
            details=details,
            original=original,
        )


class ShutdownError(MT5ExnessError):
    """Error during graceful shutdown."""

    def __init__(
        self,
        message: str = "Error during MT5 shutdown",
        details: dict[str, Any] | None = None,
        original: Exception | None = None,
    ):
        super().__init__(
            code="MT5_SHUT_001",
            message=message,
            details=details,
            original=original,
        )
