"""Logging filters for MT5-Exness automation.

Provides filter classes for suppressing noisy log patterns,
selective level filtering, and correlation ID injection.
"""

from __future__ import annotations

import logging


class HealthCheckFilter(logging.Filter):
    """Suppress health check endpoint logs to reduce noise.

    Filters out log messages containing ``/health`` with ``GET``
    to avoid filling logs with routine health probe requests.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Filter out health check messages.

        Args:
            record: The log record to check.

        Returns:
            False if the record is a health check message, True otherwise.
        """
        msg = str(record.getMessage())
        if "/health" in msg and "GET" in msg:
            return False
        return True


class ErrorLevelFilter(logging.Filter):
    """Only pass log records at ERROR level or above.

    Useful for creating a dedicated error log stream that
    excludes routine INFO and WARNING messages.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Check if the record is ERROR level or higher.

        Args:
            record: The log record to evaluate.

        Returns:
            True if level is ERROR or above, False otherwise.
        """
        return record.levelno >= logging.ERROR


class CorrelationFilter(logging.Filter):
    """Add a correlation ID to log records from thread-local or context vars.

    Enables tracing of related log entries across service boundaries
    by attaching a consistent correlation identifier.

    Args:
        correlation_id: Initial correlation ID value. Can be updated
            later via the ``correlation_id`` attribute.
    """

    def __init__(self, correlation_id: str = "") -> None:
        super().__init__()
        self.correlation_id = correlation_id

    def filter(self, record: logging.LogRecord) -> bool:
        """Attach the correlation ID to the log record.

        Sets ``record.correlation_id`` if not already present.

        Args:
            record: The log record to annotate.

        Returns:
            Always True.
        """
        if not hasattr(record, "correlation_id"):
            record.correlation_id = self.correlation_id
        return True
