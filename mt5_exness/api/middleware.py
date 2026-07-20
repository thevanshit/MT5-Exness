"""FastAPI middleware for the MT5-Exness REST API."""

from __future__ import annotations

import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from mt5_exness.exceptions import MT5ExnessError
from mt5_exness.logging import get_logger

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that logs all API requests with timing."""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Process the request
        response = await call_next(request)
        
        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000
        
        # Log the request
        logger.info(
            "API request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=f"{duration_ms:.1f}",
        )
        
        return response


def add_exception_handlers(app: FastAPI) -> None:
    """Add custom exception handlers to the FastAPI app.
    
    Args:
        app: FastAPI application instance.
    """
    
    @app.exception_handler(MT5ExnessError)
    async def mt5_exness_error_handler(request: Request, exc: MT5ExnessError):
        """Handle MT5ExnessError exceptions."""
        # Determine status code from error code prefix
        status_map = {
            "MT5_CONN": 503,
            "MT5_AUTH": 401,
            "MT5_TRADE": 422,
            "MT5_MDATA": 503,
            "MT5_CFG": 500,
            "MT5_VAL": 400,
            "MT5_SHUT": 500,
        }
        
        status_code = next(
            (v for k, v in status_map.items() if exc.code.startswith(k)),
            500,
        )
        
        return JSONResponse(
            status_code=status_code,
            content={
                "error": exc.to_dict(),
                "meta": {"timestamp": time.time()},
            },
        )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle unhandled exceptions."""
        logger.error(
            "Unhandled exception",
            error=str(exc),
            path=str(request.url.path),
        )
        
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred",
                    "details": {},
                },
                "meta": {"timestamp": time.time()},
            },
        )
