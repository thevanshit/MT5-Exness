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

type BaseStrategy struct {
	ID        string
	Name      string
	Symbol    types.Symbol
	status    atomic.Value
	params    map[string]float64
	CreatedAt time.Time
}

func NewBaseStrategy(id, name, symbol string, params map[string]float64) *BaseStrategy {
	return &BaseStrategy{
		ID:        id,
		Name:      name,
		Symbol:    types.Symbol(symbol),
		params:    params,
		CreatedAt: time.Now(),
	}
}

func (b *BaseStrategy) SetStatus(s types.StrategyStatus) { b.status.Store(s) }
func (b *BaseStrategy) GetStatus() types.StrategyStatus { return b.status.Load().(types.StrategyStatus) }
func (b *BaseStrategy) Params() map[string]float64       { return b.params }

func (b *BaseStrategy) GetParams() map[string]float64 { return b.params }

type GridStrategy struct {
	Base        *BaseStrategy
	GridLevels  int
	GridSpacing float64
	BuyQty      decimal.Decimal
	Orders      map[string]*types.Order
	mu          sync.RWMutex
	ctx         context.Context
	cancel      context.CancelFunc
	paused      atomic.Bool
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

	base := NewBaseStrategy(id, name, symbol, params)
	base.SetStatus(types.StrategyStatusStopped)

	return &GridStrategy{
		Base:        base,
		GridLevels:  levels,
		GridSpacing: spacing,
		BuyQty:      qty,
		Orders:      make(map[string]*types.Order),
	}
}

func (g *GridStrategy) GetID() string             { return g.Base.ID }
func (g *GridStrategy) GetName() string           { return g.Base.Name }
func (g *GridStrategy) GetSymbol() types.Symbol   { return g.Base.Symbol }
func (g *GridStrategy) GetStatus() types.StrategyStatus { return g.Base.GetStatus() }
func (g *GridStrategy) GetParams() map[string]float64 { return g.Base.Params() }

func (g *GridStrategy) Run(ctx context.Context, executor algo.SignalExecutor) error {
	g.ctx, g.cancel = context.WithCancel(ctx)
	g.Base.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", g.Base.ID).Msg("grid strategy running")

	levels := g.GridLevels
	spacingPct := g.GridSpacing / 100.0
	baseQty := g.BuyQty

	g.mu.Lock()
	g.Orders = make(map[string]*types.Order)
	g.mu.Unlock()

	placedOrders := make(map[int]bool)
	lastPrice := decimal.Zero

	for {
		select {
		case <-g.ctx.Done():
			for range g.Orders {
				if executor != nil {
					sig := &types.Signal{
						Symbol:     g.Base.Symbol,
						StrategyID: g.Base.ID,
						Action:     "cancel",
						Price:      decimal.Zero,
						Qty:        decimal.Zero,
						Timestamp:  time.Now().UnixMilli(),
					}
					_ = executor.Execute(sig)
				}
			}
			g.Base.SetStatus(types.StrategyStatusStopped)
			return nil
		case <-time.After(5 * time.Second):
			if g.paused.Load() || executor == nil {
				continue
			}

			if lastPrice.IsZero() {
				continue
			}

			levelCount := 0
			for i := 1; i <= levels; i++ {
				if !placedOrders[i] {
					levelPrice := lastPrice.Mul(decimal.NewFromFloat(1 - spacingPct*float64(i)))
					sig := &types.Signal{
						Symbol:     g.Base.Symbol,
						StrategyID: g.Base.ID,
						Action:     "buy",
						Price:      levelPrice,
						Qty:        baseQty,
						Timestamp:  time.Now().UnixMilli(),
					}
					_ = executor.Execute(sig)
					placedOrders[i] = true
					levelCount++
					if levelCount >= 3 {
						break
					}
				}
			}
		}
	}
}

func (g *GridStrategy) Stop() error {
	g.cancel()
	g.Base.SetStatus(types.StrategyStatusStopped)
	logger.Info().Str("strategy", g.Base.ID).Msg("grid strategy stopped")
	return nil
}

func (g *GridStrategy) Pause() error {
	g.paused.Store(true)
	g.Base.SetStatus(types.StrategyStatusPaused)
	logger.Info().Str("strategy", g.Base.ID).Msg("grid strategy paused")
	return nil
}

func (g *GridStrategy) Resume() error {
	g.paused.Store(false)
	g.Base.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", g.Base.ID).Msg("grid strategy resumed")
	return nil
}

type DCAStrategy struct {
	Base     *BaseStrategy
	Interval time.Duration
	Amount   decimal.Decimal
	ctx      context.Context
	cancel   context.CancelFunc
	paused   atomic.Bool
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

	base := NewBaseStrategy(id, name, symbol, params)
	base.SetStatus(types.StrategyStatusStopped)

	return &DCAStrategy{
		Base:     base,
		Interval: time.Duration(intervalSec) * time.Second,
		Amount:   amount,
	}
}

func (d *DCAStrategy) GetID() string             { return d.Base.ID }
func (d *DCAStrategy) GetName() string           { return d.Base.Name }
func (d *DCAStrategy) GetSymbol() types.Symbol   { return d.Base.Symbol }
func (d *DCAStrategy) GetStatus() types.StrategyStatus { return d.Base.GetStatus() }
func (d *DCAStrategy) GetParams() map[string]float64 { return d.Base.Params() }

func (d *DCAStrategy) Run(ctx context.Context, executor algo.SignalExecutor) error {
	d.ctx, d.cancel = context.WithCancel(ctx)
	d.Base.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", d.Base.ID).Msg("dca strategy running")

	ticker := time.NewTicker(d.Interval)
	defer ticker.Stop()

	for {
		select {
		case <-d.ctx.Done():
			d.Base.SetStatus(types.StrategyStatusStopped)
			return nil
		case <-ticker.C:
			if d.paused.Load() || executor == nil {
				continue
			}
			sig := &types.Signal{
				Symbol:     d.Base.Symbol,
				StrategyID: d.Base.ID,
				Action:     "dca_buy",
				Price:      decimal.Zero,
				Qty:        d.Amount,
				Timestamp:  time.Now().UnixMilli(),
			}
			if err := executor.Execute(sig); err != nil {
				logger.Error().Err(err).Str("strategy", d.Base.ID).Msg("dca signal failed")
			} else {
				logger.Info().Str("strategy", d.Base.ID).Str("amount", d.Amount.String()).Msg("dca order placed")
			}
		}
	}
}

func (d *DCAStrategy) Stop() error {
	d.cancel()
	d.Base.SetStatus(types.StrategyStatusStopped)
	return nil
}

func (d *DCAStrategy) Pause() error {
	d.paused.Store(true)
	d.Base.SetStatus(types.StrategyStatusPaused)
	return nil
}

func (d *DCAStrategy) Resume() error {
	d.paused.Store(false)
	d.Base.SetStatus(types.StrategyStatusRunning)
	return nil
}

type MomentumStrategy struct {
	Base     *BaseStrategy
	EntryRSI float64
	ExitRSI  float64
	Period   int
	Amount   decimal.Decimal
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

	base := NewBaseStrategy(id, name, symbol, params)
	base.SetStatus(types.StrategyStatusStopped)

	return &MomentumStrategy{
		Base:     base,
		EntryRSI: entryRSI,
		ExitRSI:  exitRSI,
		Period:   period,
		Amount:   amount,
	}
}

func (m *MomentumStrategy) GetID() string             { return m.Base.ID }
func (m *MomentumStrategy) GetName() string           { return m.Base.Name }
func (m *MomentumStrategy) GetSymbol() types.Symbol   { return m.Base.Symbol }
func (m *MomentumStrategy) GetStatus() types.StrategyStatus { return m.Base.GetStatus() }
func (m *MomentumStrategy) GetParams() map[string]float64 { return m.Base.Params() }

func (m *MomentumStrategy) Run(ctx context.Context, executor algo.SignalExecutor) error {
	m.ctx, m.cancel = context.WithCancel(ctx)
	m.Base.SetStatus(types.StrategyStatusRunning)
	logger.Info().Str("strategy", m.Base.ID).Msg("momentum strategy running")

	ticker := time.NewTicker(30 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-m.ctx.Done():
			m.Base.SetStatus(types.StrategyStatusStopped)
			return nil
		case <-ticker.C:
			if m.paused.Load() || executor == nil {
				continue
			}
			sig := &types.Signal{
				Symbol:     m.Base.Symbol,
				StrategyID: m.Base.ID,
				Action:     "momentum",
				Price:      decimal.Zero,
				Qty:        m.Amount,
				Timestamp:  time.Now().UnixMilli(),
			}
			if err := executor.Execute(sig); err != nil {
				logger.Error().Err(err).Str("strategy", m.Base.ID).Msg("momentum signal failed")
			}
		}
	}
}

func (m *MomentumStrategy) Stop() error {
	m.cancel()
	m.Base.SetStatus(types.StrategyStatusStopped)
	return nil
}

func (m *MomentumStrategy) Pause() error {
	m.paused.Store(true)
	m.Base.SetStatus(types.StrategyStatusPaused)
	return nil
}

func (m *MomentumStrategy) Resume() error {
	m.paused.Store(false)
	m.Base.SetStatus(types.StrategyStatusRunning)
	return nil
}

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