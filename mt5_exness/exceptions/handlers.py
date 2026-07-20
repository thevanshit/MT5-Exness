"""Error handling utilities for MT5-Exness automation.

Provides decorators, context managers, and helper functions
for safe MT5 operations with automatic error wrapping.
"""

from __future__ import annotations

import functools
import signal
from types import FrameType
from typing import Any, Callable, TypeVar

from mt5_exness.exceptions.base import (
    MT5ExnessError,
    TradingError,
)

# Type variables for decorator
F = TypeVar("F", bound=Callable[..., Any])


def safe_mt5_operation(
    error_type: type[MT5ExnessError] = TradingError,
    default_return: Any = None,
) -> Callable[[F], F]:
    """Decorator that wraps MT5 operations with error handling.

    Catches MT5ExnessError and re-raises. Wraps other exceptions
    in the specified error type.

    Args:
        error_type: The exception type to wrap errors in.
        default_return: Value to return if error_type allows graceful fallback.

    Returns:
        Decorated function.

    Example:
        @safe_mt5_operation(error_type=MarketDataError)
        def get_rates(symbol: str) -> list[dict]:
            ...
    """
    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return func(*args, **kwargs)
            except MT5ExnessError:
                raise
            except Exception as e:
                raise error_type(
                    message=f"Error in {func.__name__}: {e}",
                    details={"function": func.__name__, "args": str(args)},
                    original=e,
                ) from e
        return wrapper  # type: ignore
    return decorator


class MT5Operation:
    """Context manager for safe MT5 operations.

    Ensures proper error wrapping and logging for MT5 calls.

    Args:
        operation_name: Human-readable name for the operation.
        error_type: Exception type for failures.
        logger: Optional logger instance.

    Example:
        with MT5Operation("fetch_rates", error_type=MarketDataError):
            rates = mt5.copy_rates_from_pos(...)
    """

    def __init__(
        self,
        operation_name: str,
        error_type: type[MT5ExnessError] = TradingError,
        logger: Any = None,
    ):
        self.operation_name = operation_name
        self.error_type = error_type
        self.logger = logger

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if exc_type is None:
            return False

        # Already an MT5ExnessError, don't wrap again
        if issubclass(exc_type, MT5ExnessError):
            if self.logger:
                self.logger.error(
                    f"MT5 operation '{self.operation_name}' failed",
                    error_code=exc_val.code,
                    error_message=str(exc_val),
                )
            return False

        # Wrap in custom exception
        if self.logger:
            self.logger.error(
                f"MT5 operation '{self.operation_name}' failed unexpectedly",
                error=str(exc_val),
            )

        raise self.error_type(
            message=f"Operation '{self.operation_name}' failed: {exc_val}",
            details={"operation": self.operation_name},
            original=exc_val if isinstance(exc_val, Exception) else None,
        ) from exc_val


def setup_signal_handlers(
    shutdown_callback: Callable[[], None] | None = None
) -> None:
    """Register signal handlers for graceful shutdown.

    Handles SIGINT and SIGTERM to clean up MT5 connections.

    Args:
        shutdown_callback: Optional function to call on shutdown signal.
    """
    def _signal_handler(signum: int, frame: FrameType | None) -> None:
        signal_name = signal.Signals(signum).name
        print(f"\nReceived {signal_name}, shutting down...")
        if shutdown_callback:
            try:
                shutdown_callback()
            except Exception as e:
                print(f"Error during shutdown: {e}")
        print("Shutdown complete.")

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)
