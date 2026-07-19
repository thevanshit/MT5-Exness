# MT5-Exness Trading Terminal

A professional-grade, low-latency trading terminal for Binance spot markets, built with Go (backend) and React/TypeScript (frontend).

[![Go](https://img.shields.io/badge/Go-1.21+-00ADD8?style=flat-square&logo=go&logoColor=white)](https://go.dev)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=white)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://postgresql.org)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)
[![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)](LICENSE)

## Features

### Core Trading
- **Real-time Market Data** — Live WebSocket feeds for ticker, orderbook, candlesticks, and trades from Binance
- **Order Management System (OMS)** — Channel-based single-writer pattern for thread-safe order dispatch
- **Advanced Order Types** — Market, Limit, Stop, Stop-Limit, OCO (One-Cancels-Other), TWAP
- **Risk Management** — Position limits, drawdown tracking, circuit breaker, daily loss limits

### Algo Trading
- **Grid Trading** — Buy/sell orders placed at price intervals
- **DCA (Dollar-Cost Averaging)** — Periodic purchases
- **Momentum Strategy** — RSI-based trend following
- Full start/stop/pause/resume from UI

### Architecture
- **Backend**: Go with goroutine-per-connection WebSocket, channel-based OMS, PostgreSQL persistence
- **Frontend**: React 18 + TypeScript + Zustand + Lightweight Charts
- **Single Binary Deployment** — Frontend served from embedded static files
- **Graceful Shutdown** — Signal handling for clean termination

## Quick Start

### Prerequisites
- Go 1.21+
- Node.js 18+
- Docker (for PostgreSQL, optional)

### Build & Run

```bash
# Clone and build
make build

# Run the terminal
make run
```

Or manually:

```bash
# Build frontend
cd frontend && npm install && npm run build && cd ..

# Build backend
cd backend && go build -o mt5-exness ./cmd/serve && cd ..

# Run
./backend/mt5-exness
```

Open http://localhost:8080 in your browser.

### Development Mode

```bash
# Start frontend dev server + backend
make dev
```

### With Live Trading

```bash
export BINANCE_API_KEY=your_api_key
export BINANCE_SECRET_KEY=your_secret_key
export DATABASE_URL=postgres://user:pass@localhost:5432/trading

make run
```

### PostgreSQL Setup (Optional)

```bash
docker compose up -d
```

## Project Structure

```
MT5-Exness/
├── backend/
│   ├── cmd/serve/main.go          # Application entry point
│   └── internal/
│       ├── algo/engine.go          # Strategy engine
│       ├── binance/
│       │   ├── client.go           # REST client (HMAC signed)
│       │   └── websocket.go       # WebSocket (market + user data)
│       ├── db/db.go                # PostgreSQL repos
│       ├── httpapi/server.go       # REST API server
│       ├── market/market.go         # Multi-market data manager
│       ├── oms/oms.go               # Order management system
│       ├── oms/risk.go              # Risk manager
│       ├── orderbook/orderbook.go   # Order book with depth sync
│       ├── strategies/strategies.go # Grid, DCA, Momentum strategies
│       ├── types/types.go          # Shared domain types
│       ├── websocket/server.go     # Browser WebSocket hub
│       └── logger/logger.go         # Structured logging (zerolog)
├── frontend/
│   ├── src/
│   │   ├── App.tsx                 # Main application
│   │   ├── components/              # UI components
│   │   │   ├── Chart.tsx          # TradingView-style chart
│   │   │   ├── OrderBook.tsx       # Depth visualization
│   │   │   ├── TradePanel.tsx      # Order entry form
│   │   │   ├── StrategyPanel.tsx    # Algo strategy management
│   │   │   ├── Ticker.tsx          # Ticker tape & symbol selector
│   │   │   └── Layout.tsx          # TopBar, Sidebar, StatusBar
│   │   ├── hooks/useWebSocket.ts   # WebSocket hook with auto-reconnect
│   │   ├── store/index.ts          # Zustand state stores
│   │   ├── types/index.ts          # TypeScript interfaces
│   │   └── utils/                  # Formatters, API client
│   ├── dist/                       # Built frontend assets
│   ├── package.json
│   └── vite.config.ts
├── docker-compose.yml              # PostgreSQL service
├── Makefile                        # Build automation
└── README.md
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/balance` | Account balances |
| GET | `/api/positions` | Open positions |
| GET | `/api/orders` | Order history |
| POST | `/api/orders/place` | Place new order |
| DELETE | `/api/orders/cancel` | Cancel order |
| GET | `/api/strategies` | List strategies |
| POST | `/api/strategies/create` | Create strategy |
| PUT | `/api/strategies/{id}` | Start/stop/pause/resume |
| GET | `/api/klines` | Historical klines |
| GET | `/health` | HTTP health check |
| WS | `/ws` | WebSocket for real-time data |

## WebSocket Messages

Subscribe to streams:
```json
{"type":"subscribe","symbols":["BTCUSDT","ETHUSDT"]}
```

Receive ticker updates:
```json
{"type":"ticker","symbol":"BTCUSDT","data":{"lastPrice":80400,"priceChgPct":2.5,...}}
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection | `postgres://postgres:postgres@localhost:5432/trading?sslmode=disable` |
| `BINANCE_API_KEY` | Binance API key | — |
| `BINANCE_SECRET_KEY` | Binance secret key | — |

## Architecture Decisions

- **Single-writer OMS**: Channel-based dispatch avoids mutex contention, provides natural backpressure
- **PostgreSQL over SQLite**: SQLite has 96% concurrent-write failure rate under load
- **Embedded Hub interface**: `BinanceWS` accepts `interface{BroadcastToSymbol(string, []byte)}` to avoid circular imports
- **Strategy interface**: Uses `GetID()`/`GetName()`/`GetSymbol()` to avoid field-method name collisions
- **No external JSON library**: stdlib `encoding/json` sufficient for this scope; avoids dependency conflicts

## Makefile Targets

```
make build             Build frontend + backend binary
make run               Build and run
make dev               Dev mode (frontend + backend)
make dev-backend-only  Backend only
make clean             Remove artifacts
make test              Run backend tests
make lint              Go vet + fmt
make docker-up         Start PostgreSQL
make docker-down       Stop PostgreSQL
```

## Status

**Phase 1-4 Complete:**
- ✅ Real-time WebSocket data flow (Binance → backend → browser)
- ✅ REST API for orders, balance, klines, strategies
- ✅ User data stream for live order updates
- ✅ Strategy management (create/start/stop/pause/resume)
- ✅ Order placement (all order types in UI)
- ✅ Position tracking and PnL display
- ✅ OCO/TWAP/advanced order forms
- ✅ Chart with historical klines fetch
- ✅ Status bar with live counts
- ✅ Single binary build
- ✅ Makefile automation

**Next:** Add tests,Trailing stop in OMS, More timeframes for chart, Mobile responsive layout