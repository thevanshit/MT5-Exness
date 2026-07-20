"""FastAPI application factory for the MT5-Exness trading API."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from mt5_exness.config import get_settings
from mt5_exness.logging import setup_logging, get_logger
from mt5_exness.mt5.connector import get_connector, close_connector
from mt5_exness.api.middleware import RequestLoggingMiddleware, add_exception_handlers
from mt5_exness.api.routes.health import router as health_router
from mt5_exness.api.routes.market import router as market_router
from mt5_exness.api.routes.account import router as account_router
from mt5_exness.api.routes.trading import router as trading_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler.
    
    Initializes MT5 connection on startup and shuts down on exit.
    """
    # Startup
    settings = get_settings()
    setup_logging(settings)
    
    logger.info(
        "Starting MT5-Exness API",
        version="0.1.0",
        api_host=settings.api_host,
        api_port=settings.api_port,
    )
    
    # Auto-connect to MT5 on startup
    if settings.mt5_enable_auto_connection:
        try:
            connector = get_connector()
            connector.connect()
            logger.info("MT5 connected on startup")
        except Exception as e:
            logger.warning(
                "MT5 auto-connect failed on startup — API running in degraded mode",
                error=str(e),
            )
    
    yield
    
    # Shutdown
    logger.info("Shutting down MT5-Exness API")
    close_connector()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.
    
    Returns:
        Configured FastAPI app instance.
    """
    settings = get_settings()
    
    app = FastAPI(
        title="MT5-Exness Trading Automation API",
        description="REST API for automated trading with MetaTrader 5 and Exness",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.api_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Request logging middleware
    app.add_middleware(RequestLoggingMiddleware)
    
    # Exception handlers
    add_exception_handlers(app)
    
    # Register routers
    app.include_router(health_router, tags=["Health"])
    app.include_router(market_router)
    app.include_router(account_router)
    app.include_router(trading_router)
    
    return app


# Create the app instance
app = create_app()
