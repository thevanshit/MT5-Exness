package oms

import (
	"testing"

	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

func TestNewRiskManager(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	if rm == nil {
		t.Fatal("expected non-nil risk manager")
	}
	status := rm.GetStatus()
	if status.MaxPositions != 5 {
		t.Fatalf("expected max positions 5, got %d", status.MaxPositions)
	}
}

func TestCheckOrderPasses(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	rm.UpdateBalance("USDT", decimal.NewFromFloat(50000), decimal.NewFromFloat(0))
	req := &OrderRequest{
		Symbol: "BTCUSDT",
		Side:   types.OrderSideBuy,
		Type:   types.OrderTypeLimit,
		Qty:    decimal.NewFromFloat(1),
		Price:  decimal.NewFromFloat(50000),
	}
	err := rm.CheckOrder(req)
	if err != nil {
		t.Fatalf("expected no error, got %v", err)
	}
}

func TestCheckOrderExceedsMaxPositionSize(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	rm.UpdateBalance("USDT", decimal.NewFromFloat(50000), decimal.NewFromFloat(0))
	req := &OrderRequest{
		Symbol: "BTCUSDT",
		Side:   types.OrderSideBuy,
		Type:   types.OrderTypeLimit,
		Qty:    decimal.NewFromFloat(1),
		Price:  decimal.NewFromFloat(50000),
	}
	err := rm.CheckOrder(req)
	if err == nil {
		t.Fatal("expected error for exceeding max position size")
	}
	if _, ok := err.(*RiskError); !ok {
		t.Fatalf("expected RiskError, got %T", err)
	}
}

func TestCheckOrderExceedsMaxPositions(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		1,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	rm.UpdateBalance("USDT", decimal.NewFromFloat(50000), decimal.NewFromFloat(0))
	rm.UpdatePosition(&types.Position{Symbol: "BTCUSDT", Side: types.PositionSideLong, Qty: decimal.NewFromFloat(0.1), EntryPrice: decimal.NewFromFloat(50000)})
	req := &OrderRequest{
		Symbol: "ETHUSDT",
		Side:   types.OrderSideBuy,
		Type:   types.OrderTypeLimit,
		Qty:    decimal.NewFromFloat(1),
		Price:  decimal.NewFromFloat(3000),
	}
	err := rm.CheckOrder(req)
	if err == nil {
		t.Fatal("expected error for exceeding max positions")
	}
}

func TestCircuitBreaker(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	rm.UpdateBalance("USDT", decimal.NewFromFloat(50000), decimal.NewFromFloat(0))
	for i := 0; i < 5; i++ {
		rm.RecordFailure()
	}
	status := rm.GetStatus()
	if !status.CircuitBreaker {
		t.Fatal("expected circuit breaker to be open after 5 failures")
	}
	req := &OrderRequest{
		Symbol: "BTCUSDT",
		Side:   types.OrderSideBuy,
		Type:   types.OrderTypeLimit,
		Qty:    decimal.NewFromFloat(0.1),
		Price:  decimal.NewFromFloat(50000),
	}
	err := rm.CheckOrder(req)
	if err == nil {
		t.Fatal("expected circuit breaker error")
	}
}

func TestDailyLossLimit(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(100),
	)
	rm.UpdateBalance("USDT", decimal.NewFromFloat(50000), decimal.NewFromFloat(0))
	rm.RecordLoss(decimal.NewFromFloat(200))
	req := &OrderRequest{
		Symbol: "BTCUSDT",
		Side:   types.OrderSideBuy,
		Type:   types.OrderTypeLimit,
		Qty:    decimal.NewFromFloat(0.1),
		Price:  decimal.NewFromFloat(50000),
	}
	err := rm.CheckOrder(req)
	if err == nil {
		t.Fatal("expected daily loss limit error")
	}
}

func TestUpdateBalance(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	rm.UpdateBalance("USDT", decimal.NewFromFloat(1000), decimal.NewFromFloat(500))
	status := rm.GetStatus()
	expected := decimal.NewFromFloat(1500)
	if !status.CurrentBalance.Equal(expected) {
		t.Fatalf("expected current balance %s, got %s", expected, status.CurrentBalance)
	}
	if !status.PeakBalance.Equal(expected) {
		t.Fatalf("expected peak balance %s, got %s", expected, status.PeakBalance)
	}
	rm.UpdateBalance("USDT", decimal.NewFromFloat(2000), decimal.NewFromFloat(500))
	status = rm.GetStatus()
	expected = decimal.NewFromFloat(2500)
	if !status.CurrentBalance.Equal(expected) {
		t.Fatalf("expected updated current balance %s, got %s", expected, status.CurrentBalance)
	}
}

func TestRecordSuccessAndFailure(t *testing.T) {
	rm := NewRiskManager(
		decimal.NewFromFloat(10),
		decimal.NewFromFloat(100000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(1000),
	)
	rm.RecordFailure()
	rm.RecordFailure()
	status := rm.GetStatus()
	if status.ConsecutiveFails != 2 {
		t.Fatalf("expected 2 consecutive fails, got %d", status.ConsecutiveFails)
	}
	rm.RecordSuccess()
	status = rm.GetStatus()
	if status.ConsecutiveFails != 0 {
		t.Fatalf("expected 0 consecutive fails after success, got %d", status.ConsecutiveFails)
	}
}
