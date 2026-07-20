"""REST API for MT5-Exness trading automation.

FastAPI-based HTTP API providing endpoints for:
- Health monitoring
- Market data (symbols, rates, ticks)
- Account management (info, positions, orders, history)
- Trading operations (market/pending orders, position management)
"""

from mt5_exness.api.app import create_app, app

__all__ = [
    "create_app",
    "app",
]
