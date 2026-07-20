"""Centralized structured logging using structlog.

Provides production (JSON) and development (console) log output,
automatic file rotation, sensitive data redaction, and
correlation ID support.

Usage::

    from mt5_exness.logging import setup_logging, get_logger

    setup_logging()
    log = get_logger(__name__)
    log.info("Trade executed", symbol="EURUSD", volume=0.1)
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Any

# -------------------------------------------------------------------
# Graceful degradation: try structlog, fall back to stdlib-only
# -------------------------------------------------------------------
try:
    import structlog

    _HAS_STRUCTLOG = True
except ImportError:  # pragma: no cover
    _HAS_STRUCTLOG = False

# -------------------------------------------------------------------
# Optional settings import – config module may not exist yet
# -------------------------------------------------------------------
try:
    from mt5_exness.config.settings import get_settings as _get_settings

    _HAS_SETTINGS = True
except (ImportError, ModuleNotFoundError):
    _HAS_SETTINGS = False

# -------------------------------------------------------------------
# Defaults – mirror values from mt5_exness/config.yaml
# -------------------------------------------------------------------
_DEFAULT_LOG_LEVEL = "INFO"
_DEFAULT_LOG_FORMAT = "json"
_DEFAULT_LOG_FILE = "logs/mt5-exness.log"
_DEFAULT_LOG_MAX_SIZE = 10_485_760  # 10 MB
_DEFAULT_LOG_BACKUP_COUNT = 5
_DEFAULT_REDACT_FIELDS = ["password", "secret", "key", "token"]


# -------------------------------------------------------------------
# Internal helpers
# -------------------------------------------------------------------


def _load_settings() -> Any:
    """Load log settings from config module, env vars, or defaults.

    Tries ``mt5_exness.config.settings.get_settings()`` first.
    Falls back to environment variables, then built-in defaults.

    Returns:
        An object with ``log_level``, ``log_format``, ``log_file``,
        ``log_max_size``, ``log_backup_count``, and
        ``log_redact_fields`` attributes.
    """
    if _HAS_SETTINGS:
        try:
            return _get_settings()
        except Exception:  # noqa: BLE001
            pass

    # Build a fallback settings object from environment variables
    class _FallbackSettings:
        """Minimal settings object populated from env vars."""
        log_level: str = os.getenv("LOG_LEVEL", _DEFAULT_LOG_LEVEL)
        log_format: str = os.getenv("LOG_FORMAT", _DEFAULT_LOG_FORMAT)
        log_file: str = os.getenv("LOG_FILE", _DEFAULT_LOG_FILE)
        log_max_size: int = int(
            os.getenv("LOG_MAX_SIZE", str(_DEFAULT_LOG_MAX_SIZE))
        )
        log_backup_count: int = int(
            os.getenv("LOG_BACKUP_COUNT", str(_DEFAULT_LOG_BACKUP_COUNT))
        )
        log_redact_fields: list[str] = [
            f.strip()
            for f in os.getenv(
                "LOG_REDACT_FIELDS",
                ",".join(_DEFAULT_REDACT_FIELDS),
            ).split(",")
        ]

    return _FallbackSettings()


# -------------------------------------------------------------------
# Redaction processor
# -------------------------------------------------------------------


class RedactionProcessor:
    """Structlog processor that redacts sensitive fields.

    Scans the event dictionary for keys whose name contains any of
    the configured redact field substrings (case-insensitive) and
    replaces their values with ``"***REDACTED***"``.

    Args:
        fields: List of field name substrings to redact.
            Defaults to ``["password", "secret", "key", "token"]``.
    """

    def __init__(self, fields: list[str] | None = None) -> None:
        self.fields = [f.lower() for f in (fields or _DEFAULT_REDACT_FIELDS)]

    def __call__(
        self,
        logger: Any,  # noqa: ARG002
        method_name: str,  # noqa: ARG002
        event_dict: dict[str, Any],
    ) -> dict[str, Any]:
        """Redact sensitive values in the event dict.

        Args:
            logger: The logger instance (unused).
            method_name: The log method name (unused).
            event_dict: The structured event dictionary.

        Returns:
            The event dict with sensitive values replaced.
        """
        for key in list(event_dict.keys()):
            if any(field in key.lower() for field in self.fields):
                event_dict[key] = "***REDACTED***"
        return event_dict


# -------------------------------------------------------------------
# Public API
# -------------------------------------------------------------------


def setup_logging(settings: Any = None) -> None:
    """Configure structlog and standard library logging.

    Sets up structured logging with JSON (production) or coloured
    console (development) output, a rotating file handler, and
    automatic redaction of sensitive fields.

    This function is idempotent — calling it multiple times clears
    existing handlers before reconfiguring.

    Args:
        settings: Optional settings object with ``log_*`` attributes.
            If ``None``, settings are loaded from the config module
            or environment defaults.
    """
    if not _HAS_STRUCTLOG:
        _setup_stdlib_only(settings)
        return

    if settings is None:
        settings = _load_settings()

    # Resolve configuration values
    log_level: str = getattr(settings, "log_level", _DEFAULT_LOG_LEVEL)
    log_format: str = getattr(settings, "log_format", _DEFAULT_LOG_FORMAT)
    log_file: str = getattr(settings, "log_file", _DEFAULT_LOG_FILE)
    log_max_size: int = getattr(
        settings, "log_max_size", _DEFAULT_LOG_MAX_SIZE
    )
    log_backup_count: int = getattr(
        settings, "log_backup_count", _DEFAULT_LOG_BACKUP_COUNT
    )
    redact_fields: list[str] = getattr(
        settings, "log_redact_fields", _DEFAULT_REDACT_FIELDS
    )

    numeric_level: int = getattr(
        logging, log_level.upper(), logging.INFO
    )

    # ---- Processors shared by both structlog and the stdlib formatter ----
    shared_processors: list[Any] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.ExtraAdder(),
        structlog.processors.StackInfoRenderer(),
        RedactionProcessor(fields=redact_fields),
    ]

    # ---- Renderer: JSON for production, console for development ----
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if log_format == "json"
        else structlog.dev.ConsoleRenderer()
    )

    # ---- Configure structlog internals ----
    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # ---- Configure stdlib logging to use structlog ----
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    # Console handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    # Rotating file handler
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.RotatingFileHandler(
        filename=str(log_path),
        maxBytes=log_max_size,
        backupCount=log_backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    # Wire up the root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    # Clear existing handlers so re-initialisation is clean
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Attach standard filters
    try:
        from mt5_exness.logging.filters import (
            CorrelationFilter,
            HealthCheckFilter,
        )

        root_logger.addFilter(HealthCheckFilter())
        root_logger.addFilter(CorrelationFilter())
    except ImportError:
        pass

    # Suppress noisy libs if they are at DEBUG
    for noisy in ("httpx", "urllib3", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def _setup_stdlib_only(settings: Any = None) -> None:
    """Fallback logger configuration when structlog is unavailable.

    Configures standard library logging with a JSON-like output
    format and rotating file handler. Never raises.

    Args:
        settings: Optional settings object.
    """
    if settings is None:
        settings = _load_settings()

    log_level: str = getattr(settings, "log_level", _DEFAULT_LOG_LEVEL)
    log_file: str = getattr(settings, "log_file", _DEFAULT_LOG_FILE)
    log_max_size: int = getattr(
        settings, "log_max_size", _DEFAULT_LOG_MAX_SIZE
    )
    log_backup_count: int = getattr(
        settings, "log_backup_count", _DEFAULT_LOG_BACKUP_COUNT
    )
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    try:
        from mt5_exness.logging.formatters import (
            JSONLogFormatter,
            SensitiveDataFilter,
        )

        formatter = JSONLogFormatter()
        sensitive_filter = SensitiveDataFilter()
    except ImportError:
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s %(module)s:%(lineno)d %(message)s"
        )
        sensitive_filter = None

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.RotatingFileHandler(
        filename=str(log_path),
        maxBytes=log_max_size,
        backupCount=log_backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    if sensitive_filter is not None:
        root_logger.addFilter(sensitive_filter)

    logging.warning(
        "structlog not available — falling back to stdlib logging"
    )


def get_logger(name: str | None = None) -> Any:
    """Return a logger bound with the calling module name.

    When structlog is available this returns a
    ``structlog.stdlib.BoundLogger``. Otherwise it returns a
    standard ``logging.Logger``.

    Args:
        name: The module or component name. Defaults to
            ``__name__`` of the caller.

    Returns:
        A configured logger instance.
    """
    if _HAS_STRUCTLOG:
        return structlog.get_logger(name or __name__)

    return logging.getLogger(name or __name__)


def setup_logging_for_tests() -> None:
    """Configure logging for test environments.

    Sets console output at ``WARNING`` level with coloured
    rendering. No file handler is created. Safe to call multiple
    times.

    This function never raises — if structlog is unavailable it
    configures stdlib logging at ``WARNING`` level instead.
    """
    if not _HAS_STRUCTLOG:
        logging.basicConfig(
            level=logging.WARNING,
            stream=sys.stdout,
            format="%(levelname)s %(module)s: %(message)s",
            force=True,
        )
        return

    shared_processors: list[Any] = [
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.ExtraAdder(),
        structlog.processors.StackInfoRenderer(),
        RedactionProcessor(),
    ]

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            structlog.dev.ConsoleRenderer(),
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.WARNING)
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
