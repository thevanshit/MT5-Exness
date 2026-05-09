package orderbook

import (
	"testing"

	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

func TestNew(t *testing.T) {
	b := New("BTCUSDT", 100)
	if b.Symbol() != types.Symbol("BTCUSDT") {
		t.Fatalf("expected BTCUSDT, got %s", b.Symbol())
	}
	if b.IsSynced() {
		t.Fatal("new book should not be synced")
	}
}

func TestApplySnapshot(t *testing.T) {
	b := New("ETHUSDT", 100)
	bids := [][]string{{"2000.00", "1.5"}, {"1999.00", "2.0"}}
	asks := [][]string{{"2001.00", "1.0"}, {"2002.00", "3.0"}}
	err := b.ApplySnapshot(100, bids, asks)
	if err != nil {
		t.Fatal(err)
	}
	if !b.IsSynced() {
		t.Fatal("book should be synced after snapshot")
	}
	if b.LastUpdateID() != 100 {
		t.Fatalf("expected lastUpdateID=100, got %d", b.LastUpdateID())
	}
	bid, bidQty := b.BestBid()
	if !bid.Equal(decimal.NewFromInt(2000)) {
		t.Fatalf("expected best bid 2000, got %s", bid)
	}
	if !bidQty.Equal(decimal.NewFromFloat(1.5)) {
		t.Fatalf("expected best bid qty 1.5, got %s", bidQty)
	}
	ask, askQty := b.BestAsk()
	if !ask.Equal(decimal.NewFromInt(2001)) {
		t.Fatalf("expected best ask 2001, got %s", ask)
	}
	if !askQty.Equal(decimal.NewFromFloat(1.0)) {
		t.Fatalf("expected best ask qty 1.0, got %s", askQty)
	}
}

func TestApplyUpdate(t *testing.T) {
	b := New("BTCUSDT", 100)
	b.ApplySnapshot(100, [][]string{{"30000", "1.0"}}, [][]string{{"30001", "1.0"}})

	update := &DepthUpdate{
		FirstUpdateID:    101,
		PreFinalUpdateID: 100,
		FinalUpdateID:    101,
		Bids:             [][]string{{"30000", "0.5"}},
		Asks:             [][]string{{"30001", "2.0"}},
	}
	err := b.ApplyUpdate(update)
	if err != nil {
		t.Fatal(err)
	}
	_, bidQty := b.BestBid()
	if !bidQty.Equal(decimal.NewFromFloat(0.5)) {
		t.Fatalf("expected bid qty 0.5 after update, got %s", bidQty)
	}
	_, askQty := b.BestAsk()
	if !askQty.Equal(decimal.NewFromFloat(2.0)) {
		t.Fatalf("expected ask qty 2.0 after update, got %s", askQty)
	}
}

func TestRemoveLevel(t *testing.T) {
	b := New("BTCUSDT", 100)
	b.ApplySnapshot(1, [][]string{{"100", "1.0"}, {"99", "2.0"}}, [][]string{{"101", "1.0"}})
	update := &DepthUpdate{
		FirstUpdateID:    2,
		PreFinalUpdateID: 1,
		FinalUpdateID:    2,
		Bids:             [][]string{{"100", "0.00000000"}},
		Asks:             [][]string{},
	}
	b.ApplyUpdate(update)
	bids := b.Bids()
	if len(bids) != 1 {
		t.Fatalf("expected 1 bid after removal, got %d", len(bids))
	}
	if !bids[0].Price.Equal(decimal.NewFromInt(99)) {
		t.Fatalf("expected remaining bid price 99, got %s", bids[0].Price)
	}
}

func TestSpread(t *testing.T) {
	b := New("BTCUSDT", 100)
	b.ApplySnapshot(1, [][]string{{"100", "1.0"}}, [][]string{{"101", "1.0"}})
	spread := b.Spread()
	if !spread.Equal(decimal.NewFromInt(1)) {
		t.Fatalf("expected spread 1, got %s", spread)
	}
}

func TestMidPrice(t *testing.T) {
	b := New("BTCUSDT", 100)
	b.ApplySnapshot(1, [][]string{{"100", "1.0"}}, [][]string{{"102", "1.0"}})
	mid := b.MidPrice()
	if !mid.Equal(decimal.NewFromFloat(101)) {
		t.Fatalf("expected mid price 101, got %s", mid)
	}
}

func TestSequenceBroken(t *testing.T) {
	b := New("BTCUSDT", 100)
	b.ApplySnapshot(100, [][]string{{"50", "1.0"}}, [][]string{{"51", "1.0"}})
	update := &DepthUpdate{
		FirstUpdateID:    200,
		PreFinalUpdateID: 150,
		FinalUpdateID:    201,
		Bids:             [][]string{{"50", "2.0"}},
		Asks:             [][]string{},
	}
	err := b.ApplyUpdate(update)
	if err == nil {
		t.Fatal("expected sequence broken error")
	}
	if !IsSequenceError(err) {
		t.Fatalf("expected OrderbookError, got %T", err)
	}
}

func TestGetLevels(t *testing.T) {
	b := New("BTCUSDT", 100)
	b.ApplySnapshot(1,
		[][]string{{"100", "1"}, {"99", "2"}, {"98", "3"}},
		[][]string{{"101", "1"}, {"102", "2"}, {"103", "3"}},
	)
	bids, asks := b.GetLevels(2)
	if len(bids) != 2 {
		t.Fatalf("expected 2 bid levels, got %d", len(bids))
	}
	if len(asks) != 2 {
		t.Fatalf("expected 2 ask levels, got %d", len(asks))
	}
	if bids[0][0] != 100 {
		t.Fatalf("expected best bid 100, got %f", bids[0][0])
	}
	if asks[0][0] != 101 {
		t.Fatalf("expected best ask 101, got %f", asks[0][0])
	}
}
