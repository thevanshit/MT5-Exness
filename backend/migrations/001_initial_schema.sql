-- Migration: 001_initial_schema
-- Description: Core trading tables

BEGIN;

-- Symbols / exchange info cache
CREATE TABLE IF NOT EXISTS exchange_symbols (
    id SERIAL PRIMARY KEY,
    exchange TEXT NOT NULL DEFAULT 'binance',
    symbol TEXT NOT NULL,
    base_asset TEXT NOT NULL,
    quote_asset TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'TRADING',
    min_qty DECIMAL(18,8) NOT NULL DEFAULT 0,
    step_size DECIMAL(18,8) NOT NULL DEFAULT 0,
    tick_size DECIMAL(18,8) NOT NULL DEFAULT 0,
    min_notional DECIMAL(18,8) NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(exchange, symbol)
);

-- API keys (encrypted at rest in production — here plaintext for dev)
CREATE TABLE IF NOT EXISTS api_keys (
    id SERIAL PRIMARY KEY,
    exchange TEXT NOT NULL DEFAULT 'binance',
    label TEXT NOT NULL,
    api_key TEXT NOT NULL,
    secret_key TEXT NOT NULL,
    permissions TEXT[] NOT NULL DEFAULT '{}',
    ip_restrict TEXT, -- comma-separated CIDR
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Orders
CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    client_order_id TEXT NOT NULL UNIQUE,
    exchange_order_id TEXT,
    exchange TEXT NOT NULL DEFAULT 'binance',
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    order_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    price DECIMAL(18,8),
    stop_price DECIMAL(18,8),
    qty DECIMAL(18,8) NOT NULL,
    executed_qty DECIMAL(18,8) NOT NULL DEFAULT 0,
    avg_price DECIMAL(18,8) DEFAULT 0,
    time_in_force TEXT DEFAULT 'GTC',
    is_oco BOOLEAN NOT NULL DEFAULT FALSE,
    oco_group_id TEXT,
    strategy_id TEXT,
    error_msg TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    filled_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_orders_symbol ON orders (symbol);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status) WHERE status IN ('NEW', 'PARTIALLY_FILLED');
CREATE INDEX IF NOT EXISTS idx_orders_strategy ON orders (strategy_id) WHERE strategy_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_orders_created ON orders (created_at DESC);

-- Fills / trades
CREATE TABLE IF NOT EXISTS fills (
    id BIGSERIAL PRIMARY KEY,
    order_id BIGINT REFERENCES orders(id) ON DELETE SET NULL,
    exchange_trade_id TEXT NOT NULL,
    exchange TEXT NOT NULL DEFAULT 'binance',
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    price DECIMAL(18,8) NOT NULL,
    qty DECIMAL(18,8) NOT NULL,
    quote_qty DECIMAL(18,8) NOT NULL,
    commission DECIMAL(18,8) DEFAULT 0,
    commission_asset TEXT DEFAULT 'USDT',
    is_maker BOOLEAN DEFAULT FALSE,
    trade_time TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fills_symbol ON fills (symbol);
CREATE INDEX IF NOT EXISTS idx_fills_order ON fills (order_id);
CREATE INDEX IF NOT EXISTS idx_fills_time ON fills (trade_time DESC);

-- Positions (synced from exchange on startup + updated on fills)
CREATE TABLE IF NOT EXISTS positions (
    id SERIAL PRIMARY KEY,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    qty DECIMAL(18,8) NOT NULL DEFAULT 0,
    entry_price DECIMAL(18,8) NOT NULL DEFAULT 0,
    mark_price DECIMAL(18,8) DEFAULT 0,
    unrealised_pnl DECIMAL(18,8) DEFAULT 0,
    leverage INT DEFAULT 1,
    exchange TEXT NOT NULL DEFAULT 'binance',
    opened_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(symbol, side, exchange)
);

CREATE INDEX IF NOT EXISTS idx_positions_symbol ON positions (symbol);

-- Account balances
CREATE TABLE IF NOT EXISTS balances (
    id SERIAL PRIMARY KEY,
    asset TEXT NOT NULL,
    free DECIMAL(18,8) NOT NULL DEFAULT 0,
    locked DECIMAL(18,8) NOT NULL DEFAULT 0,
    exchange TEXT NOT NULL DEFAULT 'binance',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(asset, exchange)
);

-- Strategies
CREATE TABLE IF NOT EXISTS strategies (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    strategy_type TEXT NOT NULL,
    symbol TEXT NOT NULL,
    params JSONB NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'STOPPED',
    pnl DECIMAL(18,8) NOT NULL DEFAULT 0,
    trades_count INT NOT NULL DEFAULT 0,
    win_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_strategies_status ON strategies (status);

-- Strategy signals (audit trail)
CREATE TABLE IF NOT EXISTS strategy_signals (
    id BIGSERIAL PRIMARY KEY,
    strategy_id TEXT NOT NULL REFERENCES strategies(id) ON DELETE CASCADE,
    symbol TEXT NOT NULL,
    action TEXT NOT NULL,
    price DECIMAL(18,8),
    qty DECIMAL(18,8),
    stop_loss DECIMAL(18,8),
    take_profit DECIMAL(18,8),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_signals_strategy ON strategy_signals (strategy_id);
CREATE INDEX IF NOT EXISTS idx_signals_time ON strategy_signals (created_at DESC);

-- Risk state
CREATE TABLE IF NOT EXISTS risk_state (
    id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    peak_balance DECIMAL(18,8) NOT NULL DEFAULT 0,
    current_balance DECIMAL(18,8) NOT NULL DEFAULT 0,
    daily_loss DECIMAL(18,8) NOT NULL DEFAULT 0,
    last_reset_date DATE,
    stop_trading BOOLEAN NOT NULL DEFAULT FALSE,
    stop_reason TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Settings / config
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMIT;