package algo

import (
	"context"
	"fmt"
	"sync"
	"sync/atomic"
	"time"

	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type Strategy interface {
	GetID() string
	GetName() string
	GetSymbol() types.Symbol
	GetStatus() types.StrategyStatus
	GetParams() map[string]float64
	Run(ctx context.Context, executor SignalExecutor) error
	Stop() error
	Pause() error
	Resume() error
}

type SignalExecutor interface {
	Execute(signal *types.Signal) error
}

type Engine struct {
	mu               sync.RWMutex
	strategies       map[string]Strategy
	wg               sync.WaitGroup
	done             chan struct{}
	signalCh         chan *types.Signal
	signalReaderOnce sync.Once
	onSignal         func(*types.Signal)
	onStatus         func(string, types.WSStrategyPayload)
}

func NewEngine() *Engine {
	return &Engine{
		strategies: make(map[string]Strategy),
		done:       make(chan struct{}),
		signalCh:   make(chan *types.Signal, 1000),
	}
}

func (e *Engine) Register(s Strategy) error {
	e.mu.Lock()
	defer e.mu.Unlock()
	if _, exists := e.strategies[s.GetID()]; exists {
		return fmt.Errorf("strategy already registered: %s", s.GetID())
	}
	e.strategies[s.GetID()] = s
	logger.Info().Str("strategy", s.GetID()).Str("name", s.GetName()).Msg("strategy registered")
	return nil
}

func (e *Engine) Start(ctx context.Context, executor SignalExecutor) {
	e.mu.RLock()
	for id, s := range e.strategies {
		if s.GetStatus() == types.StrategyStatusStopped {
			continue
		}
		e.wg.Add(1)
		go func(sid string, strat Strategy) {
			defer e.wg.Done()
			logger.Info().Str("strategy", sid).Msg("strategy starting")
			if err := strat.Run(ctx, executor); err != nil {
				logger.Error().Str("strategy", sid).Err(err).Msg("strategy stopped with error")
			}
		}(id, s)
	}
	e.mu.RUnlock()

	e.wg.Add(1)
	go func() {
		defer e.wg.Done()
		for {
			select {
			case <-e.done:
				return
			case sig, ok := <-e.signalCh:
				if !ok {
					return
				}
				if e.onSignal != nil {
					e.onSignal(sig)
				}
			}
		}
	}()
	logger.Info().Int("count", len(e.strategies)).Msg("algo engine started")
}

func (e *Engine) Stop() {
	e.mu.Lock()
	defer e.mu.Unlock()
	for id, s := range e.strategies {
		if err := s.Stop(); err != nil {
			logger.Error().Str("strategy", id).Err(err).Msg("failed to stop strategy")
		}
	}
	close(e.done)
	e.wg.Wait()
	logger.Info().Msg("algo engine stopped")
}

func (e *Engine) StartStrategy(id string, ctx context.Context, executor SignalExecutor) error {
	e.mu.Lock()
	defer e.mu.Unlock()

	s, ok := e.strategies[id]
	if !ok {
		return fmt.Errorf("strategy not found: %s", id)
	}
	e.wg.Add(1)
	go func() {
		defer e.wg.Done()
		if err := s.Run(ctx, executor); err != nil {
			logger.Error().Str("strategy", id).Err(err).Msg("strategy stopped")
		}
	}()

	e.signalReaderOnce.Do(func() {
		e.wg.Add(1)
		go func() {
			defer e.wg.Done()
			for {
				select {
				case <-e.done:
					return
				case sig, ok := <-e.signalCh:
					if !ok {
						return
					}
					if e.onSignal != nil {
						e.onSignal(sig)
					}
				}
			}
		}()
	})

	logger.Info().Str("strategy", id).Msg("strategy started")
	return nil
}

func (e *Engine) StopStrategy(id string) error {
	s, ok := e.strategies[id]
	if !ok {
		return fmt.Errorf("strategy not found: %s", id)
	}
	return s.Stop()
}

func (e *Engine) PauseStrategy(id string) error {
	s, ok := e.strategies[id]
	if !ok {
		return fmt.Errorf("strategy not found: %s", id)
	}
	return s.Pause()
}

func (e *Engine) ResumeStrategy(id string) error {
	s, ok := e.strategies[id]
	if !ok {
		return fmt.Errorf("strategy not found: %s", id)
	}
	return s.Resume()
}

func (e *Engine) GetStrategy(id string) Strategy {
	e.mu.RLock()
	defer e.mu.RUnlock()
	s, _ := e.strategies[id]
	return s
}

func (e *Engine) HasStrategy(id string) bool {
	e.mu.RLock()
	defer e.mu.RUnlock()
	_, ok := e.strategies[id]
	return ok
}

func (e *Engine) ListStrategies() []Strategy {
	e.mu.RLock()
	defer e.mu.RUnlock()
	out := make([]Strategy, 0, len(e.strategies))
	for _, s := range e.strategies {
		out = append(out, s)
	}
	return out
}

func (e *Engine) OnSignal(f func(*types.Signal)) { e.onSignal = f }
func (e *Engine) OnStatus(f func(string, types.WSStrategyPayload)) { e.onStatus = f }

func (e *Engine) EmitSignal(sig *types.Signal) {
	select {
	case e.signalCh <- sig:
	default:
		logger.Warn().Str("strategy", sig.StrategyID).Msg("signal channel full, dropped")
	}
	if e.onSignal != nil {
		e.onSignal(sig)
	}
}

type BaseStrategy struct {
	ID          string
	Name        string
	Symbol      types.Symbol
	status      atomic.Value
	params      map[string]float64
	mu          sync.RWMutex
	executions  int64
	wins        int64
	totalPnL    decimal.Decimal
	CreatedAt   time.Time
}

func (b *BaseStrategy) GetID() string   { return b.ID }
func (b *BaseStrategy) GetName() string  { return b.Name }
func (b *BaseStrategy) GetSymbol() types.Symbol { return b.Symbol }
func (b *BaseStrategy) GetStatus() types.StrategyStatus { return b.status.Load().(types.StrategyStatus) }
func (b *BaseStrategy) GetParams() map[string]float64 { return b.params }

func (b *BaseStrategy) SetStatus(s types.StrategyStatus) { b.status.Store(s) }

func (b *BaseStrategy) RecordExecution(pnl decimal.Decimal) {
	atomic.AddInt64(&b.executions, 1)
	if pnl.GreaterThan(decimal.Zero) {
		atomic.AddInt64(&b.wins, 1)
	}
	b.mu.Lock()
	b.totalPnL = b.totalPnL.Add(pnl)
	b.mu.Unlock()
}

func (b *BaseStrategy) WinRate() float64 {
	exec := atomic.LoadInt64(&b.executions)
	if exec == 0 {
		return 0
	}
	w := atomic.LoadInt64(&b.wins)
	return float64(w) / float64(exec)
}

func (b *BaseStrategy) GetPnL() decimal.Decimal {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return b.totalPnL
}

func (b *BaseStrategy) Executions() int64 { return atomic.LoadInt64(&b.executions) }

func (b *BaseStrategy) ToPayload() types.WSStrategyPayload {
	b.mu.RLock()
	pnl := b.totalPnL
	b.mu.RUnlock()
	pnlF, _ := pnl.Float64()
	return types.WSStrategyPayload{
		ID:      b.ID,
		Name:    b.Name,
		Status:  string(b.GetStatus()),
		Symbol:  b.Symbol.String(),
		Params:  b.params,
		PnL:     pnlF,
		Trades:  int(atomic.LoadInt64(&b.executions)),
		WinRate: b.WinRate(),
	}
}