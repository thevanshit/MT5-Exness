# MT5-Exness Trading Automation

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18+-61DAFB?style=flat-square&logo=react&logoColor=white)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6+-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![MetaTrader5](https://img.shields.io/badge/MetaTrader5-5.0.45+-FF4500?style=flat-square)](https://www.mql5.com/en/docs/python_metatrader5)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

A full-stack trading automation platform for **MetaTrader 5** with **Exness** broker.

- **Python backend** — REST API, CLI tool, and programmatic access for market data, order management, risk controls, and account operations with structured logging and Exness-specific optimizations.
- **TypeScript frontend** — React 18 dashboard with live charts, position monitoring, and order management.

---

## Architecture

```
┌──────────────┐     HTTP/REST      ┌──────────────────┐      MT5 API      ┌─────────────┐
│  Frontend    │ ──────────────────> │   Python Backend  │ ───────────────> │  MT5/Exness │
│  React/TS    │ <────────────────── │   FastAPI + CLI   │ <─────────────── │   Terminal  │
│  Vite/Zustand│     JSON/WS        │   Pydantic/M5     │     Response     │             │
└──────────────┘                    └──────────────────┘                  └─────────────┘
```

---

## Features

### Python Backend
- **MT5 Connection Manager** — Thread-safe singleton with auto-reconnect and exponential backoff
- **Order Management** — Market, Limit, Stop orders with full SL/TP support
- **Risk Management** — Position sizing, margin checks, daily loss limits, max position limits
- **Market Data** — Real-time symbols, candlestick rates (OHLCV), ticks
- **Account Management** — Balance, equity, positions, pending orders, trade history
- **REST API** — FastAPI server with health, market data, account, and trading endpoints
- **CLI Tool** — Full-featured Click CLI for all operations
- **Structured Logging** — JSON logging with structlog, sensitive data redaction, file rotation
- **Exness-Optimized** — Symbol suffix discovery (`.m`, `.c`, `.z`, `.r`), server configuration, stop level handling

### Frontend (React/TypeScript)
- **Live Dashboard** — Real-time account overview, balance/equity charts
- **Market Data Viewer** — Candlestick charts (lightweight-charts), symbol browser
- **Position Management** — Open positions table with P&L tracking
- **Order Placement** — Market and pending order forms with risk calculation
- **State Management** — Zustand stores with type-safe React hooks

---

## Quick Start

### Backend

```bash
# Install Python dependencies
pip install -e .

# Or with dev dependencies
pip install -e ".[dev]"

# Setup environment
cp .env.example .env
# Edit .env with your MT5_ACCOUNT, MT5_PASSWORD, MT5_SERVER
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Full Stack

```bash
# Terminal 1: Python API server
uvicorn mt5_exness.api.app:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Frontend dev server
cd frontend && npm run dev
```

---

## CLI Usage

```bash
# Health
mt5 health check
mt5 health monitor --interval 5

# Account
mt5 account info
mt5 account positions
mt5 account orders
mt5 account history --days 30

# Market data
mt5 market symbols
mt5 market symbol EURUSD
mt5 market rates EURUSD --timeframe H1 --count 20
mt5 market tick XAUUSD

# Trading
mt5 trade market EURUSD buy 0.1 --sl 1.0800 --tp 1.0900
mt5 trade pending EURUSD buy limit 1.0500 0.1 --sl 1.0400 --tp 1.0700
mt5 trade close 12345678
mt5 trade size EURUSD --risk 2 --sl-points 50
mt5 trade modify 12345678 --sl 1.0700 --tp 1.1000

# System
mt5 system config
mt5 system logs

# Start the API server
mt5 api serve
```

---

## REST API

Interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/market/symbols` | All symbols |
| GET | `/market/symbols/{symbol}` | Symbol info |
| GET | `/market/rates/{symbol}` | Candlestick data |
| GET | `/market/tick/{symbol}` | Latest tick |
| GET | `/account` | Account info |
| GET | `/account/risk` | Risk metrics |
| GET | `/account/positions` | Open positions |
| GET | `/account/orders` | Pending orders |
| GET | `/account/history` | Deal and order history |
| POST | `/trade/orders/market` | Place market order |
| POST | `/trade/orders/pending` | Place pending order |
| POST | `/trade/positions/{ticket}/close` | Close position |
| PUT | `/trade/orders/{ticket}` | Modify order SL/TP |

---

## Project Structure

```
mt5_exness/                  # Python backend package
├── __init__.py              # Package version
├── __main__.py              # CLI entry point (python -m mt5_exness)
├── config.yaml              # Default configuration
│
├── config/                  # Pydantic settings + YAML/Env loading
│   ├── schema.py            # Timeframes, order types, Exness server suffixes
│   ├── settings.py          # MTSettings (Pydantic v2)
│   └── loader.py            # YAML discovery, flattening
│
├── mt5/                     # MT5 terminal connector
│   ├── connector.py         # Thread-safe singleton, auto-reconnect
│   ├── health.py            # HealthMonitor, HealthStatus
│   └── initializer.py       # Terminal path detection
│
├── market/                  # Market data access
│   ├── symbols.py           # Symbol info, discovery, Exness suffixes
│   ├── rates.py             # Candlestick data (OHLCV)
│   ├── ticks.py             # Tick data
│   └── serializers.py       # Numpy-to-native conversion
│
├── account/                 # Account data access
│   ├── info.py              # Balance, equity, margin, leverage
│   ├── positions.py         # Open positions
│   ├── orders.py            # Pending orders
│   ├── history.py           # Deal and order history
│   └── serializers.py       # Numpy-to-native conversion
│
├── trading/                 # Trading operations
│   ├── orders.py            # Market/pending order placement, modification
│   ├── positions.py         # Position closure (full, partial, by symbol)
│   ├── validation.py        # Order validation, margin checks, daily loss
│   ├── risk.py              # Position sizing, pip value, risk metrics
│   └── serializers.py       # Numpy-to-native conversion
│
├── api/                     # FastAPI REST API
│   ├── app.py               # App factory with lifespan
│   ├── middleware.py        # Request logging, exception handlers
│   ├── routes/
│   │   ├── health.py        # Health check endpoint
│   │   ├── market.py        # Market data endpoints
│   │   ├── account.py       # Account endpoints
│   │   └── trading.py       # Trading endpoints
│   └── models/
│       ├── requests.py      # Pydantic request models
│       └── responses.py     # Response models
│
├── cli/                     # Click CLI
│   ├── __init__.py          # Root CLI group
│   └── commands/
│       ├── health.py        # Health commands
│       ├── account.py       # Account commands
│       ├── market.py        # Market commands
│       ├── trading.py       # Trading commands
│       └── system.py        # System commands
│
├── exceptions/              # Domain exception hierarchy
│   ├── base.py              # ConnectionError, AuthError, TradingError, etc.
│   ├── codes.py             # MT5 return code mappings
│   └── handlers.py          # @safe_mt5_operation decorator, MT5Operation context
│
└── logging/                 # Structured logging
    ├── logger.py            # structlog setup, RedactionProcessor
    ├── filters.py           # Health check filter, correlation filter
    └── formatters.py        # JSON formatter, sensitive data filter

frontend/                    # React/TypeScript frontend
├── src/
│   ├── App.tsx              # Root component
│   ├── main.tsx             # Entry point
│   ├── components/          # Reusable UI components
│   ├── hooks/               # Custom React hooks
│   ├── store/               # Zustand state stores
│   ├── types/               # TypeScript type definitions
│   └── utils/               # Utility functions
├── public/                  # Static assets
├── index.html
├── vite.config.ts
├── tsconfig.json
└── package.json

tests/                       # Python test suite (408 tests)
├── conftest.py              # Fixtures, mocks, session-scoped env vars
├── mocks/
│   └── mt5_mock.py          # Complete MT5 mock (18 functions)
└── test_*.py                # Module-specific test files
```

---

## Configuration

The configuration is resolved with the following precedence (highest wins):

```
Environment variables → YAML file → Defaults
```

### Key Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `MT5_ACCOUNT` | MT5 account number | — |
| `MT5_PASSWORD` | MT5 account password | — |
| `MT5_SERVER` | MT5 server name | `Exness-MT5Real` |
| `API_HOST` | FastAPI bind address | `0.0.0.0` |
| `API_PORT` | FastAPI port | `8000` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `LOG_FORMAT` | Log output format (`json` or `console`) | `json` |

### Configuration File (`config.yaml`)

```yaml
mt5:
  server: "Exness-MT5Real"
  timeout: 60000
  reconnection:
    max_retries: 5
    base_delay: 1.0
    max_delay: 30.0

symbols:
  watchlist:
    - "EURUSD"
    - "GBPUSD"
    - "XAUUSD"
  suffixes:
    - ""
    - ".m"
    - ".c"
    - ".z"
    - ".r"

trading:
  max_positions: 10
  max_position_size: 100.0
  max_daily_loss: 0.0
  risk_per_trade: 2.0
```

---

## Exness-Specific Features

- **Symbol Suffix Auto-Discovery** — Tries `.m` (real), `.c` (cent), `.z` (demo), `.r` (trial raw) suffixes automatically when loading symbols
- **Multi-Server Support** — Pre-configured for `Exness-MT5Real`, `Exness-MT5Trial`, `Exness-MT5Demo`, `Exness-MT5Cent`
- **Stop Level Handling** — Respects broker-enforced `STOPS_LEVEL` to reject orders with SL/TP too close to market
- **ORDER_FILLING_IOC** — Uses Immediate-or-Cancel execution for Exness account compatibility
- **Exness-Branded Terminal** — Works with the official Exness MT5 terminal build

---

## Architecture Decisions

| Decision | Rationale |
|----------|-----------|
| **Thread-safe singleton connector** | `threading.Lock` wraps MT5 initialization to prevent concurrent access crashes |
| **Exponential backoff reconnection** | Progressive delays (1s → 30s) avoid hammering the MT5 terminal on reconnect |
| **Numpy-to-native conversion** | MT5 returns numpy arrays — custom serializers convert to plain Python types for JSON safety |
| **Structured logging with redaction** | `structlog` with `RedactionProcessor` strips passwords/secrets from log output automatically |
| **Domain exception hierarchy** | `ConnectionError`, `AuthError`, `TradingError`, etc. with MT5 return code mapping for clear error handling |
| **Pydantic v2 settings** | Type-safe configuration from YAML + env vars with validation |
| **React + Zustand frontend** | Lightweight state management with type-safe TypeScript stores and hooks |
| **Vite build tooling** | Fast HMR during development, optimized production builds |

---

## Development

```bash
# Install Python dev dependencies
pip install -e ".[dev]"

# Run tests (408 tests)
make test
# or
python -m pytest tests/ -v --cov=mt5_exness --cov-report=term-missing

# Lint
make lint
make python-lint-fix

# Type check
make python-typecheck

# Dev servers
make python-dev          # FastAPI with hot reload
cd frontend && npm run dev  # Vite dev server
```

### Docker (PostgreSQL)

```bash
docker compose up -d
```

---

## Requirements

- **Python 3.10+**
- **Node.js 18+** (for frontend development)
- **MetaTrader 5 terminal** — Standard MT5 or [Exness-branded MT5](https://www.exness.com/download/mt5/) installed on the same machine
- **Exness trading account** — Demo or real with API trading enabled

> **Note:** MetaTrader 5 is a Windows application. On macOS/Linux, run via Wine/Crossover or use a Windows VM/cloud server where MT5 is installed.

---

## License

MIT
