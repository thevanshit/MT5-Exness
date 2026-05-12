package oms

import (
	"context"
	"sync"
	"time"

	"github.com/mt5-exness/backend/internal/binance"
	"github.com/mt5-exness/backend/internal/db"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type RiskManager struct {
	maxPositionSize  decimal.Decimal
	maxTotalExposure decimal.Decimal
	maxPositions     int
	maxDrawdownPct   decimal.Decimal
	dailyLossLimit   decimal.Decimal

	peakBalance    decimal.Decimal
	startBalance   decimal.Decimal
	currentBalance decimal.Decimal
	dailyLoss      decimal.Decimal
	lastResetDate  time.Time

	circuitBreaker     bool
	consecutiveFails   int
	failThreshold      int
	cooldownPeriod     time.Duration
	lastFailureTime    time.Time

	positions map[string]*types.Position
	balances  map[string]decimal.Decimal
	mu        sync.RWMutex

	onRiskReject func(string)
}

func NewRiskManager(maxPosSize, maxExposure decimal.Decimal, maxPos int, drawdownPct, dailyLoss decimal.Decimal) *RiskManager {
	rm := &RiskManager{
		maxPositionSize:   maxPosSize,
		maxTotalExposure:  maxExposure,
		maxPositions:      maxPos,
		maxDrawdownPct:   drawdownPct,
		dailyLossLimit:   dailyLoss,
		failThreshold:    5,
		cooldownPeriod:   5 * time.Minute,
		positions:        make(map[string]*types.Position),
		balances:         make(map[string]decimal.Decimal),
	}
	rm.onRiskReject = func(msg string) {
		logger.Warn().Str("reason", msg).Msg("risk rejected order")
	}
	return rm
}

func (rm *RiskManager) CheckOrder(req *OrderRequest) error {
	rm.mu.RLock()
	cb := rm.circuitBreaker
	cbTime := rm.lastFailureTime
	cooldown := rm.cooldownPeriod
	curBal := rm.currentBalance
	peakBal := rm.peakBalance
	drawdownPct := rm.maxDrawdownPct
	dailyLoss := rm.dailyLoss
	dailyLimit := rm.dailyLossLimit
	posCount := len(rm.positions)
	maxPos := rm.maxPositions
	maxPosSize := rm.maxPositionSize
	maxExp := rm.maxTotalExposure
	rm.mu.RUnlock()

	if cb {
		if time.Since(cbTime) < cooldown {
			return &RiskError{"circuit breaker open"}
		}
		rm.mu.Lock()
		rm.circuitBreaker = false
		rm.mu.Unlock()
	}

	if decimal.Zero.GreaterThan(curBal) || (peakBal.GreaterThan(decimal.Zero) && peakBal.Sub(curBal).Div(peakBal).GreaterThan(drawdownPct)) {
		rm.onRiskReject("max drawdown exceeded")
		return &RiskError{"max drawdown exceeded"}
	}

	if dailyLoss.GreaterThan(dailyLimit) {
		rm.onRiskReject("daily loss limit exceeded")
		return &RiskError{"daily loss limit exceeded"}
	}

	if posCount >= maxPos {
		rm.onRiskReject("max positions reached")
		return &RiskError{"max positions reached"}
	}

	if req.Qty.GreaterThan(maxPosSize) {
		rm.onRiskReject("position size exceeds max")
		return &RiskError{"position size exceeds max"}
	}

	notional := req.Qty.Mul(req.Price)
	if notional.GreaterThan(maxExp) {
		rm.onRiskReject("total exposure exceeds max")
		return &RiskError{"total exposure exceeds max"}
	}

	return nil
}

func (rm *RiskManager) UpdatePosition(p *types.Position) {
	rm.mu.Lock()
	defer rm.mu.Unlock()

	rm.positions[p.Symbol.String()] = p

	totalExp := decimal.Zero
	for _, pos := range rm.positions {
		totalExp = totalExp.Add(pos.Qty.Mul(pos.EntryPrice))
	}
	if totalExp.GreaterThan(rm.maxTotalExposure) {
		rm.onRiskReject("total exposure would exceed max")
	}
}

func (rm *RiskManager) RemovePosition(symbol string) {
	rm.mu.Lock()
	defer rm.mu.Unlock()
	delete(rm.positions, symbol)
}

func (rm *RiskManager) UpdateBalance(asset string, free, locked decimal.Decimal) {
	rm.mu.Lock()
	defer rm.mu.Unlock()

	rm.balances[asset] = free.Add(locked)
	if asset == "USDT" || asset == "BUSD" || asset == "BTC" {
		rm.currentBalance = free.Add(locked)
		if rm.peakBalance.IsZero() {
			rm.peakBalance = rm.currentBalance
			rm.startBalance = rm.currentBalance
		}
		if rm.currentBalance.GreaterThan(rm.peakBalance) {
			rm.peakBalance = rm.currentBalance
		}
	}
}

func (rm *RiskManager) RecordLoss(loss decimal.Decimal) {
	if loss.GreaterThan(decimal.Zero) {
		rm.dailyLoss = rm.dailyLoss.Add(loss)
		rm.currentBalance = rm.currentBalance.Sub(loss)
	}
}

func (rm *RiskManager) RecordSuccess() {
	rm.consecutiveFails = 0
}

func (rm *RiskManager) RecordFailure() {
	rm.consecutiveFails++
	rm.lastFailureTime = time.Now()
	if rm.consecutiveFails >= rm.failThreshold {
		rm.circuitBreaker = true
	}
}

func (rm *RiskManager) ResetDailyLoss() {
	now := time.Now()
	if rm.lastResetDate.IsZero() || now.Sub(rm.lastResetDate) > 24*time.Hour {
		rm.dailyLoss = decimal.Zero
		rm.lastResetDate = now
	}
}

func (rm *RiskManager) GetStatus() *RiskStatus {
	rm.mu.RLock()
	defer rm.mu.RUnlock()
	return &RiskStatus{
		CurrentBalance:   rm.currentBalance,
		PeakBalance:      rm.peakBalance,
		DailyLoss:        rm.dailyLoss,
		DrawdownPct:      decimal.Zero,
		PositionsOpen:    len(rm.positions),
		MaxPositions:     rm.maxPositions,
		CircuitBreaker:   rm.circuitBreaker,
		ConsecutiveFails: rm.consecutiveFails,
	}
}

func (rm *RiskManager) LoadFromDB(ctx context.Context, db *db.DB) error {
	rm.ResetDailyLoss()
	return nil
}

type RiskError struct {
	Msg string
}

func (e *RiskError) Error() string { return e.Msg }

type RiskStatus struct {
	CurrentBalance   decimal.Decimal `json:"currentBalance"`
	PeakBalance      decimal.Decimal `json:"peakBalance"`
	DailyLoss        decimal.Decimal `json:"dailyLoss"`
	DrawdownPct      decimal.Decimal `json:"drawdownPct"`
	PositionsOpen    int             `json:"positionsOpen"`
	MaxPositions     int             `json:"maxPositions"`
	CircuitBreaker   bool            `json:"circuitBreaker"`
	ConsecutiveFails int             `json:"consecutiveFails"`
}

type AccountSyncer struct {
	client *binance.Client
	db     *db.DB
	oms    *OMS
	risk   *RiskManager
}

func NewAccountSyncer(client *binance.Client, db *db.DB, oms *OMS, risk *RiskManager) *AccountSyncer {
	return &AccountSyncer{
		client: client,
		db:     db,
		oms:    oms,
		risk:   risk,
	}
}

func (a *AccountSyncer) Sync(ctx context.Context) error {
	if err := a.oms.Reconcile(ctx); err != nil {
		logger.Error().Err(err).Msg("order reconciliation failed")
	}

	acct, err := a.client.GetAccount()
	if err != nil {
		return err
	}

	for _, bal := range acct.Balances {
		free, _ := decimal.NewFromString(bal.Free)
		locked, _ := decimal.NewFromString(bal.Locked)
		if free.Add(locked).IsZero() {
			continue
		}
		a.risk.UpdateBalance(bal.Asset, free, locked)
		go func(asset string, f, l decimal.Decimal) {
			a.db.UpsertBalance(ctx, asset, f, l)
		}(bal.Asset, free, locked)
	}

	logger.Info().Msg("account synced")
	return nil
}