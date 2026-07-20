"""Pydantic response models for the MT5-Exness REST API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class MetaModel(BaseModel):
    """Response metadata."""
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ErrorDetail(BaseModel):
    """Error detail model."""
    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error message")
    details: dict[str, Any] = Field(default_factory=dict, description="Additional error context")


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: ErrorDetail
    meta: MetaModel = Field(default_factory=MetaModel)


class SuccessResponse(BaseModel):
    """Standard success response."""
    data: Any
    meta: MetaModel = Field(default_factory=MetaModel)


class HealthResponse(BaseModel):
    """Health check response."""
    data: dict[str, Any]
    meta: MetaModel = Field(default_factory=MetaModel)


class AccountInfoResponse(BaseModel):
    """Account info response."""
    data: dict[str, Any]
    meta: MetaModel = Field(default_factory=MetaModel)
