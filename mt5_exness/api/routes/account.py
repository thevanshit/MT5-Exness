"""Account API routes."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from mt5_exness.account.info import get_account_info
from mt5_exness.account.positions import get_positions, get_position
from mt5_exness.account.orders import get_orders, get_order
from mt5_exness.account.history import get_history, get_orders_history
from mt5_exness.exceptions import ConnectionError, MarketDataError
from mt5_exness.logging import get_logger
from mt5_exness.trading.risk import get_account_risk_metrics

logger = get_logger(__name__)
router = APIRouter(prefix="/account", tags=["Account"])


@router.get("")
async def account_info() -> dict[str, Any]:
    """Get account information (balance, equity, margin, leverage, etc.)."""
    try:
        info = get_account_info()
        return {"data": info}
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/risk")
async def account_risk() -> dict[str, Any]:
    """Get comprehensive account risk metrics."""
    try:
        metrics = get_account_risk_metrics()
        return {"data": metrics}
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail={"code": "RISK_ERROR", "message": str(e)},
        )


@router.get("/positions")
async def positions(symbol: str | None = Query(None)) -> dict[str, Any]:
    """Get all open positions, optionally filtered by symbol."""
    try:
        data = get_positions(symbol)
        return {"data": data, "meta": {"count": len(data)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/positions/{ticket}")
async def position_by_ticket(ticket: int) -> dict[str, Any]:
    """Get a specific position by ticket number."""
    try:
        data = get_position(ticket)
        if data is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "NOT_FOUND", "message": f"Position {ticket} not found"},
            )
        return {"data": data}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/orders")
async def orders(symbol: str | None = Query(None)) -> dict[str, Any]:
    """Get all pending orders, optionally filtered by symbol."""
    try:
        data = get_orders(symbol)
        return {"data": data, "meta": {"count": len(data)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/orders/{ticket}")
async def order_by_ticket(ticket: int) -> dict[str, Any]:
    """Get a specific pending order by ticket number."""
    try:
        data = get_order(ticket)
        if data is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "NOT_FOUND", "message": f"Order {ticket} not found"},
            )
        return {"data": data}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/history")
async def history(days: int = Query(7, description="Days of history", ge=1, le=365)) -> dict[str, Any]:
    """Get deal history."""
    try:
        date_from = datetime.now() - timedelta(days=days)
        data = get_history(date_from)
        return {"data": data, "meta": {"days": days, "count": len(data)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/orders-history")
async def orders_history(days: int = Query(7, ge=1, le=365)) -> dict[str, Any]:
    """Get order history."""
    try:
        date_from = datetime.now() - timedelta(days=days)
        data = get_orders_history(date_from)
        return {"data": data, "meta": {"days": days, "count": len(data)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())
