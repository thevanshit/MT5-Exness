"""Health check API routes."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter

from mt5_exness.logging import get_logger
from mt5_exness.mt5.connector import get_connector

logger = get_logger(__name__)
router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Get connection health status.
    
    Returns the current MT5 terminal connection status including
    initialization state, login state, server info, and account balance.
    """
    connector = get_connector()
    health = connector.health_check()
    
    return {
        "data": {
            "status": health.get("status", "disconnected"),
            "initialized": health.get("initialized", False),
            "connected": health.get("connected", False),
            "server": health.get("server"),
            "account": health.get("account"),
            "balance": health.get("balance"),
            "timestamp": health.get("timestamp", time.time()),
        },
        "meta": {"timestamp": time.time()},
    }
