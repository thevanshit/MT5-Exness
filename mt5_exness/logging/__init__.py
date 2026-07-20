"""Structured logging for MT5-Exness automation.

Provides centralized logging configuration using structlog with
JSON output, file rotation, sensitive data redaction, and
correlation ID support.

Typical usage::

    from mt5_exness.logging import setup_logging, get_logger

    setup_logging()
    log = get_logger(__name__)
    log.info("Trade executed", symbol="EURUSD", volume=0.1)
"""

from mt5_exness.logging.logger import (
    RedactionProcessor,
    get_logger,
    setup_logging,
    setup_logging_for_tests,
)
from mt5_exness.logging.formatters import (
    JSONLogFormatter,
    SensitiveDataFilter,
)
from mt5_exness.logging.filters import (
    CorrelationFilter,
    ErrorLevelFilter,
    HealthCheckFilter,
)

__all__: list[str] = [
    "setup_logging",
    "get_logger",
    "setup_logging_for_tests",
    "RedactionProcessor",
    "SensitiveDataFilter",
    "JSONLogFormatter",
    "HealthCheckFilter",
    "ErrorLevelFilter",
    "CorrelationFilter",
]
