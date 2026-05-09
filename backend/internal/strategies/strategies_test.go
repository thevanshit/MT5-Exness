package strategies

import (
	"context"
	"testing"
	"time"

	"github.com/mt5-exness/backend/internal/types"
)

type mockExecutor struct{}

func (m *mockExecutor) Execute(signal *types.Signal) error { return nil }

func TestFactoryGrid(t *testing.T) {
	f := &Factory{}
	s := f.Create("grid", "g1", "Grid BTC", "BTCUSDT", map[string]float64{"levels": 5, "spacing": 1.0, "qty": 0.01})
	if s == nil {
		t.Fatal("expected non-nil grid strategy")
	}
	if s.GetID() != "g1" {
		t.Fatalf("expected id g1, got %s", s.GetID())
	}
	if s.GetName() != "Grid BTC" {
		t.Fatalf("expected name Grid BTC, got %s", s.GetName())
	}
	if s.GetSymbol() != types.Symbol("BTCUSDT") {
		t.Fatalf("expected symbol BTCUSDT, got %s", s.GetSymbol())
	}
	if s.GetStatus() != types.StrategyStatusStopped {
		t.Fatalf("expected initial status stopped, got %s", s.GetStatus())
	}
}

func TestFactoryDCA(t *testing.T) {
	f := &Factory{}
	s := f.Create("dca", "d1", "DCA ETH", "ETHUSDT", map[string]float64{"amount": 100, "interval": 3600})
	if s == nil {
		t.Fatal("expected non-nil dca strategy")
	}
	if s.GetID() != "d1" {
		t.Fatalf("expected id d1, got %s", s.GetID())
	}
	if s.GetName() != "DCA ETH" {
		t.Fatalf("expected name DCA ETH, got %s", s.GetName())
	}
}

func TestFactoryMomentum(t *testing.T) {
	f := &Factory{}
	s := f.Create("momentum", "m1", "Momentum SOL", "SOLUSDT", map[string]float64{"entryRSI": 30, "exitRSI": 70, "period": 14, "amount": 1})
	if s == nil {
		t.Fatal("expected non-nil momentum strategy")
	}
	if s.GetID() != "m1" {
		t.Fatalf("expected id m1, got %s", s.GetID())
	}
}

func TestFactoryUnknown(t *testing.T) {
	f := &Factory{}
	s := f.Create("unknown", "x1", "Unknown", "BTCUSDT", nil)
	if s != nil {
		t.Fatal("expected nil for unknown strategy type")
	}
}

func TestGridLifecycle(t *testing.T) {
	f := &Factory{}
	s := f.Create("grid", "g2", "Grid Test", "BTCUSDT", map[string]float64{"levels": 3, "spacing": 0.5, "qty": 0.001})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	go s.Run(ctx, &mockExecutor{})
	time.Sleep(50 * time.Millisecond)

	if s.GetStatus() != types.StrategyStatusRunning {
		t.Fatalf("expected status running after start, got %s", s.GetStatus())
	}

	err := s.Pause()
	if err != nil {
		t.Fatal(err)
	}
	if s.GetStatus() != types.StrategyStatusPaused {
		t.Fatalf("expected status paused, got %s", s.GetStatus())
	}

	err = s.Resume()
	if err != nil {
		t.Fatal(err)
	}
	if s.GetStatus() != types.StrategyStatusRunning {
		t.Fatalf("expected status running after resume, got %s", s.GetStatus())
	}

	err = s.Stop()
	if err != nil {
		t.Fatal(err)
	}
	if s.GetStatus() != types.StrategyStatusStopped {
		t.Fatalf("expected status stopped after stop, got %s", s.GetStatus())
	}
}

func TestDCALifecycle(t *testing.T) {
	f := &Factory{}
	s := f.Create("dca", "d2", "DCA Test", "ETHUSDT", map[string]float64{"amount": 50, "interval": 60})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	go s.Run(ctx, &mockExecutor{})
	time.Sleep(50 * time.Millisecond)

	if s.GetStatus() != types.StrategyStatusRunning {
		t.Fatalf("expected status running, got %s", s.GetStatus())
	}

	s.Pause()
	if s.GetStatus() != types.StrategyStatusPaused {
		t.Fatalf("expected status paused, got %s", s.GetStatus())
	}

	s.Resume()
	if s.GetStatus() != types.StrategyStatusRunning {
		t.Fatalf("expected status running, got %s", s.GetStatus())
	}

	s.Stop()
	if s.GetStatus() != types.StrategyStatusStopped {
		t.Fatalf("expected status stopped, got %s", s.GetStatus())
	}
}

func TestMomentumLifecycle(t *testing.T) {
	f := &Factory{}
	s := f.Create("momentum", "m2", "Momentum Test", "SOLUSDT", map[string]float64{"entryRSI": 25, "exitRSI": 75, "period": 10, "amount": 0.5})
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	go s.Run(ctx, &mockExecutor{})
	time.Sleep(50 * time.Millisecond)

	if s.GetStatus() != types.StrategyStatusRunning {
		t.Fatalf("expected status running, got %s", s.GetStatus())
	}

	s.Pause()
	if s.GetStatus() != types.StrategyStatusPaused {
		t.Fatalf("expected status paused, got %s", s.GetStatus())
	}

	s.Stop()
	if s.GetStatus() != types.StrategyStatusStopped {
		t.Fatalf("expected status stopped, got %s", s.GetStatus())
	}
}

func TestGridDefaultParams(t *testing.T) {
	g := NewGridStrategy("g3", "Grid Defaults", "BTCUSDT", map[string]float64{})
	if g.GridLevels != 10 {
		t.Fatalf("expected default levels 10, got %d", g.GridLevels)
	}
	if g.GridSpacing != 0.5 {
		t.Fatalf("expected default spacing 0.5, got %f", g.GridSpacing)
	}
	if !g.BuyQty.Equal(g.BuyQty) {
		t.Fatal("expected non-zero default qty")
	}
}

func TestDCADefaultParams(t *testing.T) {
	d := NewDCAStrategy("d3", "DCA Defaults", "ETHUSDT", map[string]float64{})
	expected := 3600 * time.Second
	if d.Interval != expected {
		t.Fatalf("expected default interval %s, got %s", expected, d.Interval)
	}
}

func TestMomentumDefaultParams(t *testing.T) {
	m := NewMomentumStrategy("m3", "Momentum Defaults", "SOLUSDT", map[string]float64{})
	if m.EntryRSI != 30 {
		t.Fatalf("expected default entryRSI 30, got %f", m.EntryRSI)
	}
	if m.ExitRSI != 70 {
		t.Fatalf("expected default exitRSI 70, got %f", m.ExitRSI)
	}
	if m.Period != 14 {
		t.Fatalf("expected default period 14, got %d", m.Period)
	}
}
