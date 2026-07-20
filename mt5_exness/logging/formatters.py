"""Custom log formatters for MT5-Exness automation."""

from __future__ import annotations

import json
import logging
import re
from typing import Any


class SensitiveDataFilter(logging.Filter):
    """Filter that redacts sensitive fields from log records.

    Scans log messages and structured data for patterns matching
    sensitive field names (password, secret, key, token) and replaces
    their values with a redacted placeholder.

    Args:
        fields: List of field names to redact. Defaults to common
            sensitive field names.
    """

    def __init__(self, fields: list[str] | None = None) -> None:
        super().__init__()
        self.fields = fields or ["password", "secret", "key", "token"]

    def filter(self, record: logging.LogRecord) -> bool:
        """Redact sensitive fields in the record's args and msg.

        Args:
            record: The log record to filter.

        Returns:
            Always True (never discards records, only modifies them).
        """
        # Redact in msg if it contains sensitive patterns
        if isinstance(record.msg, str):
            for field in self.fields:
                if field.lower() in record.msg.lower():
                    record.msg = self._redact_message(record.msg, field)

        # Redact in args (tuples or dicts)
        if record.args:
            record.args = tuple(
                self._redact_arg(arg) for arg in record.args
            )

        return True

    def _redact_message(self, msg: str, field: str) -> str:
        """Redact values following ``field=`` or ``field:`` patterns.

        Args:
            msg: The log message string.
            field: The field name to redact values for.

        Returns:
            Message with sensitive values replaced.
        """
        pattern = re.compile(
            rf"({re.escape(field)}\s*[=:]\s*)(\S+)",
            re.IGNORECASE,
        )
        return pattern.sub(r"\1***REDACTED***", msg)

    def _redact_arg(self, arg: Any) -> Any:
        """Redact sensitive dict keys in args.

        Args:
            arg: An argument from the log record.

        Returns:
            The argument with sensitive dict values redacted.
        """
        if isinstance(arg, dict):
            return {
                k: "***REDACTED***"
                if any(fld in str(k).lower() for fld in self.fields)
                else v
                for k, v in arg.items()
            }
        return arg


class JSONLogFormatter(logging.Formatter):
    """Format log records as JSON lines for structured log ingestion.

    Produces single-line JSON records suitable for log shippers
    (Filebeat, Fluentd, etc.) and centralized log systems.

    Timestamps are ISO 8601 formatted. Exception tracebacks are
    included when present.
    """

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record as a JSON string.

        Args:
            record: The log record to format.

        Returns:
            A JSON-encoded string representing the log entry.
        """
        log_entry: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
        }

        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)

        if hasattr(record, "extra") and record.extra:
            log_entry["extra"] = record.extra

        return json.dumps(log_entry, default=str)
