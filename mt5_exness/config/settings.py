"""Application settings for MT5-Exness automation.

Provides a Pydantic-based configuration model that loads settings
from YAML files and environment variables, with environment variables
taking precedence over YAML defaults.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from mt5_exness.config.loader import flatten_config, load_yaml_config


class MTSettings(BaseSettings):
    """Application configuration for MT5-Exness trading automation.

    Loads settings from a YAML configuration file first, then applies
    environment variable overrides. Environment variables use the ``MT5_``
    prefix (e.g., ``MT5_ACCOUNT``, ``MT5_PASSWORD``).

    Configuration sections:
        - **MT5 Connection**: Account credentials and terminal settings
        - **Reconnection**: Auto-reconnect behaviour
        - **Symbols**: Market symbol watchlist and suffixes
        - **Timeframes**: MT5 timeframe constant mappings
        - **Logging**: Log level, format, file rotation
        - **API**: REST API host, port, CORS
        - **Trading**: Position sizing, risk, slippage
    """

    # ── MT5 Connection ──────────────────────────────────────────────
    mt5_account: int = Field(
        default=0,
        description="MT5 account number (REQUIRED — set via MT5_ACCOUNT env var)",
    )
    mt5_password: SecretStr = Field(
        default=...,
        description="MT5 account password (REQUIRED — set via MT5_PASSWORD env var)",
    )
    mt5_server: str = Field(
        default="Exness-MT5Real",
        description="MT5 server name (e.g., Exness-MT5Real)",
    )
    mt5_path: str = Field(
        default="",
        description="Path to MT5 terminal executable (Windows only)",
    )
    mt5_timeout: int = Field(
        default=60000,
        description="MT5 connection timeout in milliseconds",
    )
    mt5_enable_auto_connection: bool = Field(
        default=True,
        description="Automatically connect to MT5 on startup",
    )

    # ── Reconnection ────────────────────────────────────────────────
    reconnection_max_retries: int = Field(
        default=5,
        description="Maximum number of reconnection attempts",
    )
    reconnection_base_delay: float = Field(
        default=1.0,
        description="Initial reconnection delay in seconds",
    )
    reconnection_max_delay: float = Field(
        default=30.0,
        description="Maximum reconnection delay in seconds",
    )

    # ── Symbols ─────────────────────────────────────────────────────
    symbols_watchlist: list[str] = Field(
        default=["EURUSD", "GBPUSD", "XAUUSD", "BTCUSD", "ETHUSD"],
        description="List of symbols to monitor and trade",
    )
    symbols_suffixes: list[str] = Field(
        default=["", ".m", ".c", ".z", ".r"],
        description="Exness symbol suffixes to try when loading",
    )

    # ── Timeframes ───────────────────────────────────────────────────
    timeframes: dict[str, int] = Field(
        default={
            "M1": 1,
            "M5": 5,
            "M15": 15,
            "M30": 30,
            "H1": 60,
            "H4": 240,
            "D1": 1440,
            "W1": 10080,
            "MN1": 43200,
        },
        description="Mapping of timeframe names to MT5 constant values",
    )

    # ── Logging ─────────────────────────────────────────────────────
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )
    log_format: str = Field(
        default="json",
        description="Log output format: 'json' or 'console'",
    )
    log_file: str = Field(
        default="logs/mt5-exness.log",
        description="Path to the log file",
    )
    log_max_size: int = Field(
        default=10_485_760,
        description="Maximum log file size in bytes before rotation (default 10 MB)",
    )
    log_backup_count: int = Field(
        default=5,
        description="Number of rotated log files to retain",
    )
    log_redact_fields: list[str] = Field(
        default=["password", "secret", "key", "token"],
        description="Field name patterns to redact in log output",
    )

    # ── API ──────────────────────────────────────────────────────────
    api_host: str = Field(
        default="0.0.0.0",
        description="REST API bind address",
    )
    api_port: int = Field(
        default=8000,
        description="REST API port number",
    )
    api_reload: bool = Field(
        default=False,
        description="Enable hot-reload for development",
    )
    api_cors_origins: list[str] = Field(
        default=["*"],
        description="Allowed CORS origins",
    )

    # ── Trading ──────────────────────────────────────────────────────
    trading_max_positions: int = Field(
        default=10,
        description="Maximum number of concurrent open positions",
    )
    trading_max_position_size: float = Field(
        default=100.0,
        description="Maximum position size in lots",
    )
    trading_max_daily_loss: float = Field(
        default=0.0,
        description="Maximum daily loss before stopping (0 = unlimited)",
    )
    trading_default_slippage: int = Field(
        default=10,
        description="Default slippage in points",
    )
    trading_risk_per_trade: float = Field(
        default=2.0,
        description="Risk per trade as percentage of account equity",
    )

    # ── Pydantic Configuration ───────────────────────────────────────
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        secrets_dir="/run/secrets",
        extra="ignore",
        validate_default=True,
    )

    # ── Validators ───────────────────────────────────────────────────

    @field_validator("mt5_account")
    @classmethod
    def validate_account(cls, v: int) -> int:
        """Ensure the MT5 account number is a positive integer."""
        if v <= 0:
            raise ValueError(
                f"mt5_account must be a positive integer, got {v}. "
                "Set MT5_ACCOUNT in your .env file or environment."
            )
        return v

    @field_validator("mt5_password")
    @classmethod
    def validate_password(cls, v: SecretStr) -> SecretStr:
        """Ensure the MT5 password is not empty."""
        if not v.get_secret_value():
            raise ValueError(
                "mt5_password must not be empty. "
                "Set MT5_PASSWORD in your .env file or environment."
            )
        return v

    # ── YAML Loading ─────────────────────────────────────────────────

    @classmethod
    def load_from_yaml(cls, path: str | None = None) -> dict[str, Any]:
        """Load configuration defaults from a YAML file.

        Reads the YAML configuration and flattens it into a dictionary
        of field names suitable for passing to the constructor.

        Args:
            path: Path to the YAML config file. If ``None``, auto-discover.

        Returns:
            Dictionary of configuration values keyed by field name.
        """
        raw = load_yaml_config(path)
        flat = flatten_config(raw)
        return cls._map_yaml_to_fields(flat)

    @staticmethod
    def _map_yaml_to_fields(flat: dict[str, Any]) -> dict[str, Any]:
        """Map flattened YAML keys to MTSettings field names.

        Converts dot-separated YAML keys (e.g., ``mt5.server``) to
        the corresponding field names (e.g., ``mt5_server``).

        Args:
            flat: Flattened configuration dictionary.

        Returns:
            Dictionary with field-name keys.
        """
        mapping: dict[str, Any] = {}
        for key, value in flat.items():
            # Convert dot-separated keys to underscore: mt5.server -> mt5_server
            field_name = key.replace(".", "_")
            mapping[field_name] = value
        return mapping

    def model_post_init(self, __context: Any) -> None:
        """Apply YAML configuration defaults after model initialisation.

        Loads the YAML config file and applies values for any fields
        that are still at their class defaults. Environment variables
        and explicitly provided constructor arguments take precedence
        and will **not** be overwritten.

        Args:
            __context: Pydantic internal context (unused).
        """
        try:
            yaml_values = self.load_from_yaml()
        except FileNotFoundError:
            return  # No YAML file — use defaults and env vars as-is

        for field_name, yaml_value in yaml_values.items():
            if not hasattr(self, field_name):
                continue
            current = getattr(self, field_name)
            # Get the field info to check the default (access from the class, not instance)
            model_field = type(self).model_fields.get(field_name)
            if model_field is None:
                continue
            default = model_field.default
            # Only apply YAML value if the current value matches the class default
            # (meaning it wasn't overridden by env var or constructor arg)
            if current == default:
                # Handle SecretStr wrapping for password field
                if field_name == "mt5_password" and isinstance(yaml_value, str):
                    from pydantic import SecretStr

                    yaml_value = SecretStr(yaml_value)
                setattr(self, field_name, yaml_value)

    def __repr__(self) -> str:
        """Return a safe representation with secrets redacted."""
        return (
            f"MTSettings(mt5_account={self.mt5_account}, "
            f"mt5_server='{self.mt5_server}', "
            f"log_level='{self.log_level}', "
            f"api_host='{self.api_host}', "
            f"api_port={self.api_port})"
        )


# ── Singleton ────────────────────────────────────────────────────────


@lru_cache(maxsize=1)
def get_settings(yaml_path: str | None = None) -> MTSettings:
    """Return a cached singleton :class:`MTSettings` instance.

    Loads configuration from YAML first, then applies environment
    variable overrides. The result is cached so subsequent calls
    return the same instance.

    Args:
        yaml_path: Optional explicit path to ``config.yaml``.
            If ``None``, auto-discover.

    Returns:
        The application-wide settings instance.
    """
    yaml_values = MTSettings.load_from_yaml(yaml_path)
    return MTSettings(**yaml_values)
