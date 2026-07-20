"""Pytest fixtures for MT5-Exness trading automation tests.

Sets required environment variables before any project modules are loaded
to ensure MTSettings can be initialised during import time (e.g., FastAPI
``app = create_app()`` at module level in ``api/app.py``).

⚠️  These env vars are visible to ALL tests. Tests that don't need them
should use ``monkeypatch.delenv()`` or set more specific values.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
import yaml

# ── Environment ──────────────────────────────────────────────────────
# Set required MT5 credentials before any project module imports
# trigger get_settings() — e.g., api/app.py has app = create_app()
# at module level which calls get_settings() at import time.
# Without env_prefix, pydantic-settings matches the uppercase field name,
# so MT5_ACCOUNT maps to field 'mt5_account', etc.
os.environ.setdefault("MT5_ACCOUNT", "12345678")
os.environ.setdefault("MT5_PASSWORD", "test_trader_pwd")
os.environ.setdefault("MT5_SERVER", "Exness-MT5Trial")


@pytest.fixture(scope="session")
def project_root() -> Path:
    """Return the absolute path to the project root directory."""
    return Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def config_path(project_root: Path) -> Path:
    """Return the path to the default YAML configuration file."""
    return project_root / "mt5_exness" / "config.yaml"


@pytest.fixture(scope="session")
def default_config(config_path: Path) -> dict[str, Any]:
    """Load and return the default configuration as a dictionary."""
    with open(config_path) as f:
        return yaml.safe_load(f)


@pytest.fixture
def sample_symbols() -> list[str]:
    """Return a list of sample trading symbols for testing."""
    return ["EURUSD", "GBPUSD", "XAUUSD"]


@pytest.fixture
def sample_timeframes() -> dict[str, int]:
    """Return a dictionary of sample timeframes for testing."""
    return {
        "M1": 1,
        "M5": 5,
        "M15": 15,
        "H1": 60,
        "D1": 1440,
    }
