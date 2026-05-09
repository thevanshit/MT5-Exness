package db

import (
	"context"
	"fmt"
	"time"

	"github.com/jmoiron/sqlx"
	_ "github.com/lib/pq"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type DB struct {
	*sqlx.DB
}

func Connect(connString string) (*DB, error) {
	db, err := sqlx.Connect("postgres", connString)
	if err != nil {
		return nil, fmt.Errorf("connecting to db: %w", err)
	}
	db.SetMaxOpenConns(25)
	db.SetMaxIdleConns(10)
	db.SetConnMaxLifetime(5 * time.Minute)
	logger.Info().Str("conn_string", connString[:minLen(connString)]+"...").Msg("connected to postgres")
	return &DB{DB: db}, nil
}

func minLen(s string) int {
	if len(s) < 20 {
		return len(s)
	}
	return 20
}

func (db *DB) RunMigrations(migrationsPath string) error {
	migrations := []string{
		`CREATE TABLE IF NOT EXISTS exchange_symbols (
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
		)`,
		`CREATE TABLE IF NOT EXISTS api_keys (
			id SERIAL PRIMARY KEY,
			exchange TEXT NOT NULL DEFAULT 'binance',
			label TEXT NOT NULL,
			api_key TEXT NOT NULL,
			secret_key TEXT NOT NULL,
			permissions TEXT[] NOT NULL DEFAULT '{}',
			ip_restrict TEXT,
			is_active BOOLEAN NOT NULL DEFAULT TRUE,
			created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
		)`,
		`CREATE TABLE IF NOT EXISTS orders (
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
		)`,
		`CREATE INDEX IF NOT EXISTS idx_orders_symbol ON orders (symbol)`,
		`CREATE INDEX IF NOT EXISTS idx_orders_status ON orders (status) WHERE status IN ('NEW', 'PARTIALLY_FILLED')`,
		`CREATE INDEX IF NOT EXISTS idx_orders_strategy ON orders (strategy_id) WHERE strategy_id IS NOT NULL`,
		`CREATE TABLE IF NOT EXISTS fills (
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
		)`,
		`CREATE INDEX IF NOT EXISTS idx_fills_symbol ON fills (symbol)`,
		`CREATE INDEX IF NOT EXISTS idx_fills_order ON fills (order_id)`,
		`CREATE TABLE IF NOT EXISTS positions (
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
		)`,
		`CREATE TABLE IF NOT EXISTS balances (
			id SERIAL PRIMARY KEY,
			asset TEXT NOT NULL,
			free DECIMAL(18,8) NOT NULL DEFAULT 0,
			locked DECIMAL(18,8) NOT NULL DEFAULT 0,
			exchange TEXT NOT NULL DEFAULT 'binance',
			updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
			UNIQUE(asset, exchange)
		)`,
		`CREATE TABLE IF NOT EXISTS strategies (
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
		)`,
		`CREATE INDEX IF NOT EXISTS idx_strategies_status ON strategies (status)`,
		`CREATE TABLE IF NOT EXISTS strategy_signals (
			id BIGSERIAL PRIMARY KEY,
			strategy_id TEXT NOT NULL REFERENCES strategies(id) ON DELETE CASCADE,
			symbol TEXT NOT NULL,
			action TEXT NOT NULL,
			price DECIMAL(18,8),
			qty DECIMAL(18,8),
			stop_loss DECIMAL(18,8),
			take_profit DECIMAL(18,8),
			created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
		)`,
		`CREATE INDEX IF NOT EXISTS idx_signals_strategy ON strategy_signals (strategy_id)`,
		`CREATE TABLE IF NOT EXISTS risk_state (
			id INT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
			peak_balance DECIMAL(18,8) NOT NULL DEFAULT 0,
			current_balance DECIMAL(18,8) NOT NULL DEFAULT 0,
			daily_loss DECIMAL(18,8) NOT NULL DEFAULT 0,
			last_reset_date DATE,
			stop_trading BOOLEAN NOT NULL DEFAULT FALSE,
			stop_reason TEXT,
			updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
		)`,
		`CREATE TABLE IF NOT EXISTS settings (
			key TEXT PRIMARY KEY,
			value JSONB NOT NULL,
			updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
		)`,
	}

	for _, m := range migrations {
		if _, err := db.Exec(m); err != nil {
			return fmt.Errorf("migration failed: %w", err)
		}
	}
	logger.Info().Msg("database migrations applied")
	return nil
}

func (db *DB) UpsertOrder(ctx context.Context, o *types.Order) error {
	query := `
	INSERT INTO orders (client_order_id, exchange_order_id, exchange, symbol, side, order_type, status, price, stop_price, qty, executed_qty, avg_price, time_in_force, is_oco, oco_group_id, strategy_id)
	VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16)
	ON CONFLICT (client_order_id) DO UPDATE SET
		exchange_order_id = EXCLUDED.exchange_order_id,
		status = EXCLUDED.status,
		executed_qty = EXCLUDED.executed_qty,
		avg_price = EXCLUDED.avg_price,
		updated_at = NOW(),
		filled_at = CASE WHEN EXCLUDED.status = 'FILLED' THEN NOW() ELSE orders.filled_at END
	`
	_, err := db.ExecContext(ctx, query,
		o.ClientOrderID, o.ExchangeOrderID, o.Symbol, o.Side, o.Type,
		o.Status, o.Price.String(), o.StopPrice.String(), o.Qty.String(),
		o.ExecutedQty.String(), o.AvgPrice.String(), o.TimeInForce,
		false, "", o.StrategyID,
	)
	return err
}

func (db *DB) InsertFill(ctx context.Context, f *types.Fill) error {
	query := `
	INSERT INTO fills (order_id, exchange_trade_id, exchange, symbol, side, price, qty, quote_qty, commission, commission_asset, is_maker, trade_time)
	VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
	`
	_, err := db.ExecContext(ctx, query,
		nil, f.TradeID, "binance", f.Symbol, f.Side, f.Price.String(), f.Qty.String(),
		f.QuoteQty.String(), f.Commission.String(), f.CommissionAsset.String(), f.IsMaker, time.UnixMilli(f.TradeTime),
	)
	return err
}

func (db *DB) UpsertPosition(ctx context.Context, p *types.Position) error {
	query := `
	INSERT INTO positions (symbol, side, qty, entry_price, mark_price, unrealised_pnl, leverage, exchange, opened_at, updated_at)
	VALUES ($1,$2,$3,$4,$5,$6,$7,$8,NOW(),NOW())
	ON CONFLICT (symbol, side, exchange) DO UPDATE SET
		qty = EXCLUDED.qty,
		entry_price = EXCLUDED.entry_price,
		mark_price = EXCLUDED.mark_price,
		unrealised_pnl = EXCLUDED.unrealised_pnl,
		updated_at = NOW()
	`
	_, err := db.ExecContext(ctx, query, p.Symbol, p.Side, p.Qty.String(), p.EntryPrice.String(), p.MarkPrice.String(), p.PnL.String(), p.Leverage, "binance")
	return err
}

func (db *DB) UpsertBalance(ctx context.Context, asset string, free, locked decimal.Decimal) error {
	query := `
	INSERT INTO balances (asset, free, locked, exchange, updated_at)
	VALUES ($1,$2,$3,'binance',NOW())
	ON CONFLICT (asset, exchange) DO UPDATE SET
		free = EXCLUDED.free,
		locked = EXCLUDED.locked,
		updated_at = NOW()
	`
	_, err := db.ExecContext(ctx, query, asset, free.String(), locked.String())
	return err
}

func (db *DB) GetOpenOrders(ctx context.Context) ([]types.Order, error) {
	var rows []struct {
		ID            int64
		ClientOrderID string
		ExchangeID    string
		Symbol        string
		Side          string
		Type          string
		Status        string
		Price         string
		StopPrice     string
		Qty           string
		ExecutedQty   string
		AvgPrice      string
		StrategyID    string
		CreatedAt     time.Time
	}
	err := db.SelectContext(ctx, &rows, "SELECT * FROM orders WHERE status IN ('NEW','PARTIALLY_FILLED')")
	if err != nil {
		return nil, err
	}
	orders := make([]types.Order, 0, len(rows))
	for _, r := range rows {
		price, _ := decimal.NewFromString(r.Price)
		sp, _ := decimal.NewFromString(r.StopPrice)
		qty, _ := decimal.NewFromString(r.Qty)
		eq, _ := decimal.NewFromString(r.ExecutedQty)
		ap, _ := decimal.NewFromString(r.AvgPrice)
		orders = append(orders, types.Order{
			ClientOrderID: r.ClientOrderID,
			ExchangeOrderID: r.ExchangeID,
			Symbol: types.Symbol(r.Symbol),
			Side: types.OrderSide(r.Side),
			Type: types.OrderType(r.Type),
			Status: types.OrderStatus(r.Status),
			Price: price, StopPrice: sp, Qty: qty,
			ExecutedQty: eq, AvgPrice: ap,
			StrategyID: r.StrategyID,
		})
	}
	return orders, nil
}

func (db *DB) GetActiveStrategies(ctx context.Context) ([]types.StrategyRow, error) {
	var rows []struct {
		ID           string
		Name         string
		StrategyType string
		Symbol       string
		Params       string
		Status       string
		PnL          string
		TradesCount  int
		WinCount     int
		CreatedAt    time.Time
	}
	err := db.SelectContext(ctx, &rows, "SELECT * FROM strategies WHERE status != 'STOPPED'")
	if err != nil {
		return nil, err
	}
	strats := make([]types.StrategyRow, 0, len(rows))
	for _, r := range rows {
		pnl, _ := decimal.NewFromString(r.PnL)
		strats = append(strats, types.StrategyRow{
			ID: r.ID, Name: r.Name, StrategyType: r.StrategyType,
			Symbol: r.Symbol, Status: types.StrategyStatus(r.Status),
			PnL: pnl, TradesCount: r.TradesCount, WinCount: r.WinCount,
		})
	}
	return strats, nil
}

type OrderRepo struct {
	db *DB
}

func NewOrderRepo(db *DB) *OrderRepo { return &OrderRepo{db: db} }

func (r *OrderRepo) Upsert(ctx context.Context, o *types.Order) error { return r.db.UpsertOrder(ctx, o) }
func (r *OrderRepo) GetOpen(ctx context.Context) ([]types.Order, error) { return r.db.GetOpenOrders(ctx) }
func (r *OrderRepo) InsertFill(ctx context.Context, f *types.Fill) error { return r.db.InsertFill(ctx, f) }

type PositionRepo struct {
	db *DB
}

func NewPositionRepo(db *DB) *PositionRepo { return &PositionRepo{db: db} }
func (r *PositionRepo) Upsert(ctx context.Context, p *types.Position) error { return r.db.UpsertPosition(ctx, p) }

type BalanceRepo struct {
	db *DB
}

func NewBalanceRepo(db *DB) *BalanceRepo { return &BalanceRepo{db: db} }
func (r *BalanceRepo) Upsert(ctx context.Context, asset string, free, locked decimal.Decimal) error { return r.db.UpsertBalance(ctx, asset, free, locked) }

type StrategyRepo struct {
	db *DB
}

func NewStrategyRepo(db *DB) *StrategyRepo { return &StrategyRepo{db: db} }

func (r *StrategyRepo) GetActive(ctx context.Context) ([]types.StrategyRow, error) { return r.db.GetActiveStrategies(ctx) }

func (r *StrategyRepo) Upsert(ctx context.Context, s *types.StrategyRow) error {
	query := `
	INSERT INTO strategies (id, name, strategy_type, symbol, params, status, pnl, trades_count, win_count)
	VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
	ON CONFLICT (id) DO UPDATE SET
		name = EXCLUDED.name, params = EXCLUDED.params, status = EXCLUDED.status,
		pnl = EXCLUDED.pnl, trades_count = EXCLUDED.trades_count, win_count = EXCLUDED.win_count,
		updated_at = NOW()
	`
	params := `{}`
	_, err := r.db.ExecContext(ctx, query, s.ID, s.Name, s.StrategyType, s.Symbol, params, s.Status, s.PnL.String(), s.TradesCount, s.WinCount)
	return err
}