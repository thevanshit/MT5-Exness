"""Trading API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from mt5_exness.exceptions import TradingError, ValidationError
from mt5_exness.logging import get_logger
from mt5_exness.trading.orders import (
    place_market_order,
    place_pending_order,
    modify_position,
    modify_order,
    cancel_order,
)
from mt5_exness.trading.positions import (
    close_position,
    close_positions_by_symbol,
    close_all_positions,
)
from mt5_exness.trading.risk import calculate_position_size
from mt5_exness.api.models.requests import (
    MarketOrderRequest,
    PendingOrderRequest,
    ModifyPositionRequest,
    ModifyOrderRequest,
    PositionSizeRequest,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/trade", tags=["Trading"])


@router.post("/orders/market")
async def market_order(request: MarketOrderRequest) -> dict[str, Any]:
    """Place a market order (buy/sell) at current market price."""
    try:
        result = place_market_order(
            symbol=request.symbol,
            volume=request.volume,
            side=request.side,
            sl=request.sl,
            tp=request.tp,
            deviation=request.deviation,
            magic=request.magic,
            comment=request.comment,
        )
        return {"data": result, "meta": {"operation": "market_order"}}
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=e.to_dict())
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/orders/pending")
async def pending_order(request: PendingOrderRequest) -> dict[str, Any]:
    """Place a pending order (limit/stop)."""
    try:
        result = place_pending_order(
            symbol=request.symbol,
            volume=request.volume,
            side=request.side,
            order_type=request.order_type,
            price=request.price,
            sl=request.sl,
            tp=request.tp,
            deviation=request.deviation,
            magic=request.magic,
            comment=request.comment,
            expiration=request.expiration,
        )
        return {"data": result, "meta": {"operation": "pending_order"}}
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=e.to_dict())
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/positions/{ticket}/modify")
async def modify_position_endpoint(ticket: int, request: ModifyPositionRequest) -> dict[str, Any]:
    """Modify Stop Loss and/or Take Profit on an open position."""
    try:
        result = modify_position(ticket, sl=request.sl, tp=request.tp)
        return {"data": result, "meta": {"operation": "modify_position", "ticket": ticket}}
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/orders/{ticket}/modify")
async def modify_order_endpoint(ticket: int, request: ModifyOrderRequest) -> dict[str, Any]:
    """Modify a pending order."""
    try:
        result = modify_order(
            ticket,
            price=request.price,
            sl=request.sl,
            tp=request.tp,
            expiration=request.expiration,
        )
        return {"data": result, "meta": {"operation": "modify_order", "ticket": ticket}}
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/orders/{ticket}/cancel")
async def cancel_order_endpoint(ticket: int) -> dict[str, Any]:
    """Cancel/remove a pending order."""
    try:
        result = cancel_order(ticket)
        return {"data": result, "meta": {"operation": "cancel_order", "ticket": ticket}}
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/positions/{ticket}/close")
async def close_position_endpoint(ticket: int) -> dict[str, Any]:
    """Close an open position by ticket number."""
    try:
        result = close_position(ticket)
        return {"data": result, "meta": {"operation": "close_position", "ticket": ticket}}
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/positions/close-all")
async def close_all_positions_endpoint() -> dict[str, Any]:
    """Close all open positions."""
    try:
        results = close_all_positions()
        return {"data": results, "meta": {"operation": "close_all", "count": len(results)}}
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/positions/close-symbol/{symbol}")
async def close_symbol_positions(symbol: str) -> dict[str, Any]:
    """Close all positions for a specific symbol."""
    try:
        results = close_positions_by_symbol(symbol)
        return {"data": results, "meta": {"operation": f"close_{symbol}", "count": len(results)}}
    except TradingError as e:
        raise HTTPException(status_code=422, detail=e.to_dict())


@router.post("/calculate-size")
async def calculate_size(request: PositionSizeRequest) -> dict[str, Any]:
    """Calculate position size based on risk percentage."""
    try:
        size = calculate_position_size(
            symbol=request.symbol,
            risk_percent=request.risk_percent,
            stop_loss_points=request.stop_loss_points,
        )
        return {"data": {"symbol": request.symbol, "position_size": size}}
    except (ValidationError, TradingError) as e:
        raise HTTPException(status_code=400, detail=e.to_dict())
