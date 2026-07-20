"""Market data API routes."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from mt5_exness.config import Timeframe
from mt5_exness.exceptions import MarketDataError
from mt5_exness.logging import get_logger
from mt5_exness.market.symbols import get_symbols, get_symbol_info, get_watchlist_symbols
from mt5_exness.market.rates import get_rates
from mt5_exness.market.ticks import get_tick, get_ticks_from

logger = get_logger(__name__)
router = APIRouter(prefix="/market", tags=["Market Data"])


@router.get("/symbols")
async def list_symbols() -> dict[str, Any]:
    """Get all available trading symbols."""
    try:
        symbols = get_symbols()
        return {"data": symbols, "meta": {"count": len(symbols)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/symbols/watchlist")
async def watchlist_symbols() -> dict[str, Any]:
    """Get configured watchlist symbols."""
    try:
        symbols = get_watchlist_symbols()
        return {"data": symbols, "meta": {"count": len(symbols)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/symbols/{symbol}")
async def symbol_info(symbol: str) -> dict[str, Any]:
    """Get detailed information for a specific symbol."""
    try:
        info = get_symbol_info(symbol)
        if info is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "NOT_FOUND", "message": f"Symbol '{symbol}' not found"},
            )
        return {"data": info}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/rates/{symbol}")
async def rates(
    symbol: str,
    timeframe: str = Query("H1", description="Timeframe (M1, M5, M15, M30, H1, H4, D1, W1, MN1)"),
    count: int = Query(100, description="Number of candles", ge=1, le=1000),
) -> dict[str, Any]:
    """Get candlestick/rate data for a symbol."""
    try:
        tf = Timeframe[timeframe.upper()]
    except KeyError:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_TIMEFRAME",
                "message": f"Invalid timeframe: {timeframe}",
                "details": {"valid_values": [t.name for t in Timeframe]},
            },
        )
    
    try:
        data = get_rates(symbol, tf, count)
        return {"data": data, "meta": {"symbol": symbol, "timeframe": timeframe, "count": len(data)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/rates/{symbol}/{timeframe}")
async def rates_timeframe(
    symbol: str,
    timeframe: str,
    count: int = Query(100, ge=1, le=1000),
) -> dict[str, Any]:
    """Get rate data by symbol and specific timeframe."""
    return await rates(symbol, timeframe, count)


@router.get("/tick/{symbol}")
async def tick(symbol: str) -> dict[str, Any]:
    """Get the latest tick for a symbol."""
    try:
        data = get_tick(symbol)
        if data is None:
            raise HTTPException(
                status_code=404,
                detail={"code": "NOT_FOUND", "message": f"Symbol '{symbol}' not found or no tick data"},
            )
        return {"data": data}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())


@router.get("/ticks/{symbol}")
async def ticks(
    symbol: str,
    hours: int = Query(1, description="Hours of tick history to fetch", ge=1, le=48),
) -> dict[str, Any]:
    """Get recent tick data for a symbol."""
    try:
        date_from = datetime.now() - timedelta(hours=hours)
        data = get_ticks_from(symbol, date_from)
        return {"data": data, "meta": {"symbol": symbol, "hours": hours, "count": len(data)}}
    except MarketDataError as e:
        raise HTTPException(status_code=503, detail=e.to_dict())
