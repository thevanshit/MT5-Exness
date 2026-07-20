"""Configuration loading utilities for MT5-Exness automation.

Provides file discovery, YAML parsing, and environment variable
resolution for the application configuration pipeline.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


def find_config_path() -> Path:
    """Find the config.yaml relative to the project root.

    Searches upward from the package directory for ``mt5_exness/config.yaml``.
    Falls back to the current working directory if not found in the package.

    Returns:
        Absolute path to the discovered config.yaml.

    Raises:
        FileNotFoundError: If config.yaml cannot be found in either location.
    """
    # Start from this file's directory and look for mt5_exness/config.yaml
    current = Path(__file__).resolve().parent.parent  # mt5_exness/
    config_path = current / "config.yaml"
    if config_path.exists():
        return config_path
    # Fall back to CWD
    cwd_config = Path.cwd() / "config.yaml"
    if cwd_config.exists():
        return cwd_config
    raise FileNotFoundError(
        f"config.yaml not found at {config_path} or {cwd_config}"
    )


def load_yaml_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML configuration file.

    Args:
        path: Path to config.yaml. If ``None``, auto-discover via
            :func:`find_config_path`.

    Returns:
        Dictionary of configuration values. Returns an empty dict if
        the file does not exist.
    """
    if path is None:
        try:
            path = find_config_path()
        except FileNotFoundError:
            return {}

    path = Path(path)

    if not path.exists():
        return {}

    with open(path, "r") as f:
        config = yaml.safe_load(f)

    return config if config else {}


def get_env_override(env_var: str, prefix: str = "MT5_") -> str | None:
    """Get environment variable with optional prefix stripping.

    Checks the exact name first, then tries with the configured prefix.

    Args:
        env_var: Environment variable name (with or without prefix).
        prefix: Prefix to try (default: ``MT5_``).

    Returns:
        Value if found, ``None`` otherwise.
    """
    value = os.environ.get(env_var)
    if value is not None:
        return value
    # Try with prefix
    prefixed = f"{prefix}{env_var}"
    return os.environ.get(prefixed)


def flatten_config(config: dict[str, Any], parent_key: str = "") -> dict[str, Any]:
    """Flatten nested config dict to dot-separated keys for env var matching.

    Converts a nested dictionary like ``{"mt5": {"server": "..."}}`` into
    ``{"mt5.server": "..."}`` for easier environment variable matching.

    Args:
        config: Nested configuration dictionary.
        parent_key: Key prefix for recursion (used internally).

    Returns:
        Flattened dictionary with dot-separated keys.
    """
    items: dict[str, Any] = {}
    for key, value in config.items():
        new_key = f"{parent_key}.{key}" if parent_key else key
        if isinstance(value, dict):
            items.update(flatten_config(value, new_key))
        else:
            items[new_key] = value
    return items
