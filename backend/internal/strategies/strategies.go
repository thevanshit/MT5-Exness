package strategies

import (
	"context"
	"sync"
	"sync/atomic"
	"time"

	"github.com/mt5-exness/backend/internal/algo"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type GridStrategy struct {
	*algo.BaseStrategy
	gridLevels int
	gridSpacing float64
	buyQty     decimal.Decimal
	orders     map[string]*types.Order
	mu         sync.RWMutex
	ctx        context.Context
	cancel     context.CancelFunc
	paused     atomic.Bool
}

func NewGridStrategy(id, name, symbol string, params map[string]float64) *GridStrategy {
	levels := int(params["levels"])
	if levels <= 0 {
		levels = 10
	}
	spacing := params["spacing"]
	if spacing <= 0 {
		spacing = 0.5
	}
	qty := decimal.NewFromFloat(params["qty"])
	if qty.IsZero() {
		qty = decimal.NewFromFloat(0.001)
	}

	base := &algo.BaseStrategy{
		ID:        id,
		Name:      name,
		Symbol:    types.Symbol(symbol),
		params:    params,
		createdAt: time.Now(),
	}
	base.SetStatus(types.StrategyStatusStopped)

	return &GridStrategy{
		BaseStrategy: base,
		gridLevels:  levels,
		gridSpacing: spacing,
		buyQty:      qty,
		orders:      make(map[string]*types.Order),
	}
}

func (g *GridStrategy) Run(ctx context.Context, executor algo.SignalExecutor) error {
	g.ctx, g.cancel = context.WithCancel(ctx)
	g.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", g.ID).Msg("grid strategy running")

	ticker := time.NewTicker(5 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-g.ctx.Done():
			g.SetStatus(types.StrategyStatusStopped)
			return nil
		case <-ticker.C:
			if g.paused.Load() {
				continue
			}
		}
	}
}

func (g *GridStrategy) Stop() error {
	g.cancel()
	g.SetStatus(types.StrategyStatusStopped)
	logger.Info().Str("strategy", g.ID).Msg("grid strategy stopped")
	return nil
}

func (g *GridStrategy) Pause() error {
	g.paused.Store(true)
	g.SetStatus(types.StrategyStatusPaused)
	logger.Info().Str("strategy", g.ID).Msg("grid strategy paused")
	return nil
}

func (g *GridStrategy) Resume() error {
	g.paused.Store(false)
	g.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", g.ID).Msg("grid strategy resumed")
	return nil
}

func (g *GridStrategy) SetStatus(s types.StrategyStatus) { g.BaseStrategy.SetStatus(s) }

type DCAStrategy struct {
	*algo.BaseStrategy
	interval     time.Duration
	amount       decimal.Decimal
	ctx          context.Context
	cancel       context.CancelFunc
	paused       atomic.Bool
}

func NewDCAStrategy(id, name, symbol string, params map[string]float64) *DCAStrategy {
	intervalSec := params["interval"]
	if intervalSec <= 0 {
		intervalSec = 3600
	}
	amount := decimal.NewFromFloat(params["amount"])
	if amount.IsZero() {
		amount = decimal.NewFromFloat(10)
	}

	base := &algo.BaseStrategy{
		ID:        id,
		Name:      name,
		Symbol:    types.Symbol(symbol),
		params:    params,
		createdAt: time.Now(),
	}
	base.SetStatus(types.StrategyStatusStopped)

	return &DCAStrategy{
		BaseStrategy: base,
		interval:    time.Duration(intervalSec) * time.Second,
		amount:      amount,
	}
}

func (d *DCAStrategy) Run(ctx context.Context, executor algo.SignalExecutor) error {
	d.ctx, d.cancel = context.WithCancel(ctx)
	d.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", d.ID).Msg("dca strategy running")

	ticker := time.NewTicker(d.interval)
	defer ticker.Stop()

	for {
		select {
		case <-d.ctx.Done():
			d.SetStatus(types.StrategyStatusStopped)
			return nil
		case <-ticker.C:
			if d.paused.Load() {
				continue
			}
		}
	}
}

func (d *DCAStrategy) Stop() error {
	d.cancel()
	d.SetStatus(types.StrategyStatusStopped)
	return nil
}

func (d *DCAStrategy) Pause() error {
	d.paused.Store(true)
	d.SetStatus(types.StrategyStatusPaused)
	return nil
}

func (d *DCAStrategy) Resume() error {
	d.paused.Store(false)
	d.SetStatus(types.StrategyStatusRunning)
	return nil
}

func (d *DCAStrategy) SetStatus(s types.StrategyStatus) { d.BaseStrategy.SetStatus(s) }

type MomentumStrategy struct {
	*algo.BaseStrategy
	entryRSI float64
	exitRSI  float64
	period   int
	amount   decimal.Decimal
	ctx      context.Context
	cancel   context.CancelFunc
	paused   atomic.Bool
}

func NewMomentumStrategy(id, name, symbol string, params map[string]float64) *MomentumStrategy {
	entryRSI := params["entryRSI"]
	if entryRSI <= 0 {
		entryRSI = 30
	}
	exitRSI := params["exitRSI"]
	if exitRSI <= 0 {
		exitRSI = 70
	}
	period := int(params["period"])
	if period <= 0 {
		period = 14
	}
	amount := decimal.NewFromFloat(params["amount"])
	if amount.IsZero() {
		amount = decimal.NewFromFloat(0.01)
	}

	base := &algo.BaseStrategy{
		ID:        id,
		Name:      name,
		Symbol:    types.Symbol(symbol),
		params:    params,
		createdAt: time.Now(),
	}
	base.SetStatus(types.StrategyStatusStopped)

	return &MomentumStrategy{
		BaseStrategy: base,
		entryRSI:    entryRSI,
		exitRSI:     exitRSI,
		period:      period,
		amount:      amount,
	}
}

func (m *MomentumStrategy) Run(ctx context.Context, executor algo.SignalExecutor) error {
	m.ctx, m.cancel = context.WithCancel(ctx)
	m.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", m.ID).Msg("momentum strategy running")

	ticker := time.NewTicker(30 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-m.ctx.Done():
			m.SetStatus(types.StrategyStatusStopped)
			return nil
		case <-ticker.C:
			if m.paused.Load() {
				continue
			}
		}
	}
}

func (m *MomentumStrategy) Stop() error {
	m.cancel()
	m.SetStatus(types.StrategyStatusStopped)
	return nil
}

func (m *MomentumStrategy) Pause() error {
	m.paused.Store(true)
	m.SetStatus(types.StrategyStatusPaused)
	return nil
}

func (m *MomentumStrategy) Resume() error {
	m.paused.Store(false)
	m.SetStatus(types.StrategyStatusRunning)
	return nil
}

func (m *MomentumStrategy) SetStatus(s types.StrategyStatus) { m.BaseStrategy.SetStatus(s) }

type Factory struct{}

func (f *Factory) Create(strategyType, id, name, symbol string, params map[string]float64) algo.Strategy {
	switch strategyType {
	case "grid":
		return NewGridStrategy(id, name, symbol, params)
	case "dca":
		return NewDCAStrategy(id, name, symbol, params)
	case "momentum":
		return NewMomentumStrategy(id, name, symbol, params)
	default:
		return nil
	}
}