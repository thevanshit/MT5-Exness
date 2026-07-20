"""Pydantic request models for the MT5-Exness REST API."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class MarketOrderRequest(BaseModel):
    """Market order placement request."""
    symbol: str = Field(..., description="Trading symbol (e.g., EURUSD)", min_length=1)
    volume: float = Field(..., description="Trade volume in lots", gt=0)
    side: str = Field(..., description="Order side: 'buy' or 'sell'", pattern="^(buy|sell)$")
    sl: float = Field(0.0, description="Stop Loss price (0 = none)")
    tp: float = Field(0.0, description="Take Profit price (0 = none)")
    deviation: Optional[int] = Field(None, description="Slippage in points")
    magic: int = Field(0, description="Expert Advisor ID")
    comment: str = Field("", description="Order comment", max_length=64)


class PendingOrderRequest(BaseModel):
    """Pending order placement request."""
    symbol: str = Field(..., description="Trading symbol", min_length=1)
    volume: float = Field(..., description="Trade volume in lots", gt=0)
    side: str = Field(..., description="Order side", pattern="^(buy|sell)$")
    order_type: str = Field(
        ...,
        description="Pending order type",
        pattern="^(buy_limit|sell_limit|buy_stop|sell_stop)$",
    )
    price: float = Field(..., description="Order price", gt=0)
    sl: float = Field(0.0, description="Stop Loss price")
    tp: float = Field(0.0, description="Take Profit price")
    deviation: Optional[int] = Field(None, description="Slippage in points")
    magic: int = Field(0, description="Expert Advisor ID")
    comment: str = Field("", description="Order comment", max_length=64)
    expiration: Optional[datetime] = Field(None, description="Order expiration datetime")


class ModifyPositionRequest(BaseModel):
    """Position SL/TP modification request."""
    sl: float = Field(0.0, description="New Stop Loss price (0 = keep current)")
    tp: float = Field(0.0, description="New Take Profit price (0 = keep current)")


class ModifyOrderRequest(BaseModel):
    """Pending order modification request."""
    price: float = Field(0.0, description="New order price (0 = keep current)")
    sl: float = Field(0.0, description="New Stop Loss (0 = keep current)")
    tp: float = Field(0.0, description="New Take Profit (0 = keep current)")
    expiration: Optional[datetime] = Field(None, description="New expiration datetime")


class ClosePositionRequest(BaseModel):
    """Position close request."""
    ticket: int = Field(..., description="Position ticket number", gt=0)
    deviation: Optional[int] = Field(None, description="Slippage in points")
    comment: str = Field("Close position", description="Close comment", max_length=64)


class RatesQuery(BaseModel):
    """Rate query parameters."""
    symbol: str = Field(..., description="Trading symbol")
    timeframe: str = Field("H1", description="Timeframe (M1, M5, M15, M30, H1, H4, D1, W1, MN1)")
    count: int = Field(100, description="Number of candles", ge=1, le=1000)


class HistoryQuery(BaseModel):
    """History query parameters."""
    days: int = Field(7, description="Days of history to fetch", ge=1, le=365)


class PositionSizeRequest(BaseModel):
    """Position size calculation request."""
    symbol: str = Field(..., description="Trading symbol", min_length=1)
    risk_percent: Optional[float] = Field(None, description="Risk per trade as % of balance", gt=0, le=100)
    stop_loss_points: Optional[int] = Field(None, description="Stop loss in points", gt=0)
