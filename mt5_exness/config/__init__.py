"""Configuration management for MT5-Exness automation.

Provides Pydantic-based settings with YAML + env var loading,
timeframe enums, and configuration discovery utilities.
"""

from mt5_exness.config.loader import find_config_path, load_yaml_config
from mt5_exness.config.schema import (
    EXNESS_SERVER_SUFFIXES,
    ORDER_TYPE_MAP,
    ORDER_TYPE_NAMES,
    TRADE_ACTION_MAP,
    Timeframe,
)
from mt5_exness.config.settings import MTSettings, get_settings

__all__ = [
    "MTSettings",
    "get_settings",
    "Timeframe",
    "EXNESS_SERVER_SUFFIXES",
    "ORDER_TYPE_MAP",
    "ORDER_TYPE_NAMES",
    "TRADE_ACTION_MAP",
    "find_config_path",
    "load_yaml_config",
]
