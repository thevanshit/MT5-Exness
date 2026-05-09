package market

import (
	"testing"

	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

func TestNewCandleStore(t *testing.T) {
	cs := NewCandleStore("BTCUSDT", "1m")
	if cs.Symbol() != types.Symbol("BTCUSDT") {
		t.Fatalf("expected BTCUSDT, got %s", cs.Symbol())
	}
	if cs.Timeframe() != "1m" {
		t.Fatalf("expected 1m, got %s", cs.Timeframe())
	}
	candles := cs.GetAll()
	if len(candles) != 0 {
		t.Fatalf("expected 0 candles, got %d", len(candles))
	}
}

func TestCandleStoreAddOrUpdate(t *testing.T) {
	cs := NewCandleStore("BTCUSDT", "1m")
	ts := int64(1000000)
	newCandle := cs.AddOrUpdate(ts, d("50000"), d("51000"), d("49000"), d("50500"), d("100"), 10)
	if !newCandle {
		t.Fatal("expected new candle")
	}
	candles := cs.GetAll()
	if len(candles) != 1 {
		t.Fatalf("expected 1 candle, got %d", len(candles))
	}
	if !candles[0].Open.Equal(d("50000")) {
		t.Fatalf("expected open 50000, got %s", candles[0].Open)
	}
}

func TestCandleStoreUpdateExisting(t *testing.T) {
	cs := NewCandleStore("BTCUSDT", "1m")
	ts := int64(1000000)
	cs.AddOrUpdate(ts, d("50000"), d("51000"), d("49000"), d("50500"), d("100"), 10)
	isNew := cs.AddOrUpdate(ts, d("50000"), d("52000"), d("48000"), d("51000"), d("200"), 15)
	if isNew {
		t.Fatal("expected update, not new candle")
	}
	last := cs.GetLast()
	if last == nil {
		t.Fatal("expected non-nil last candle")
	}
	if !last.High.Equal(d("52000")) {
		t.Fatalf("expected updated high 52000, got %s", last.High)
	}
	if !last.Volume.Equal(d("200")) {
		t.Fatalf("expected updated volume 200, got %s", last.Volume)
	}
}

func TestCandleStoreMultipleCandles(t *testing.T) {
	cs := NewCandleStore("BTCUSDT", "1m")
	for i := 0; i < 10; i++ {
		ts := int64(1000000 + i*60000)
		cs.AddOrUpdate(ts, d("50000"), d("51000"), d("49000"), d("50500"), d("100"), 5)
	}
	candles := cs.GetAll()
	if len(candles) != 10 {
		t.Fatalf("expected 10 candles, got %d", len(candles))
	}
	last5 := cs.GetLastN(5)
	if len(last5) != 5 {
		t.Fatalf("expected 5 candles from GetLastN, got %d", len(last5))
	}
}

func TestMultiMarketManager(t *testing.T) {
	mm := NewMultiMarketManager()
	btc := mm.Register("BTCUSDT", 100)
	if btc == nil {
		t.Fatal("expected non-nil market data")
	}
	eth := mm.Register("ETHUSDT", 100)
	if eth == nil {
		t.Fatal("expected non-nil market data")
	}
	all := mm.All()
	if len(all) != 2 {
		t.Fatalf("expected 2 market data entries, got %d", len(all))
	}
	got := mm.Get("BTCUSDT")
	if got == nil {
		t.Fatal("expected to get BTCUSDT market data")
	}
	dup := mm.Register("BTCUSDT", 100)
	if dup != btc {
		t.Fatal("expected same instance for duplicate register")
	}
}

func TestUpdateTicker(t *testing.T) {
	mm := NewMultiMarketManager()
	mm.Register("BTCUSDT", 100)
	ticker := &types.Ticker{
		Symbol:    "BTCUSDT",
		LastPrice: decimal.NewFromFloat(50000),
	}
	mm.UpdateTicker(ticker)
	gotTicker := mm.Ticker("BTCUSDT")
	if gotTicker == nil {
		t.Fatal("expected non-nil ticker")
	}
	if !gotTicker.LastPrice.Equal(decimal.NewFromFloat(50000)) {
		t.Fatalf("expected last price 50000, got %s", gotTicker.LastPrice)
	}
	md := mm.Get("BTCUSDT")
	if md == nil {
		t.Fatal("expected non-nil market data")
	}
	if md.Ticker() == nil {
		t.Fatal("expected non-nil ticker on market data")
	}
}

func TestAllTickers(t *testing.T) {
	mm := NewMultiMarketManager()
	mm.Register("BTCUSDT", 100)
	mm.Register("ETHUSDT", 100)
	mm.UpdateTicker(&types.Ticker{Symbol: "BTCUSDT", LastPrice: d("50000")})
	mm.UpdateTicker(&types.Ticker{Symbol: "ETHUSDT", LastPrice: d("3000")})
	tickers := mm.AllTickers()
	if len(tickers) != 2 {
		t.Fatalf("expected 2 tickers, got %d", len(tickers))
	}
}

func d(s string) decimal.Decimal {
	d, _ := decimal.NewFromString(s)
	return d
}

func TestCandleManager(t *testing.T) {
	cm := NewCandleManager("BTCUSDT")
	cs := cm.RegisterTimeframe("1m")
	if cs == nil {
		t.Fatal("expected non-nil candle store")
	}
	cs2 := cm.RegisterTimeframe("1m")
	if cs != cs2 {
		t.Fatal("expected same store for duplicate timeframe register")
	}
	cs3 := cm.RegisterTimeframe("5m")
	if cs == cs3 {
		t.Fatal("expected different store for 5m")
	}
	tfs := cm.AllTimeframes()
	if len(tfs) != 2 {
		t.Fatalf("expected 2 timeframes, got %d", len(tfs))
	}
	all := cm.GetAll()
	if len(all) != 2 {
		t.Fatalf("expected 2 stores, got %d", len(all))
	}
}
