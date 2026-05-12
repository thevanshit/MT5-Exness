package market

import (
	"sync"
	"sync/atomic"
	"time"

	"github.com/mt5-exness/backend/internal/orderbook"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

const maxCandleHistory = 2000

type CandleStore struct {
	symbol   types.Symbol
	timeframe string
	mu       sync.RWMutex
	candles  []types.Candle
	last     atomic.Pointer[types.Candle]
	closed   atomic.Bool
}

func NewCandleStore(symbol types.Symbol, tf string) *CandleStore {
	return &CandleStore{
		symbol:   symbol,
		timeframe: tf,
		candles:  make([]types.Candle, 0, maxCandleHistory),
	}
}

func (cs *CandleStore) Symbol() types.Symbol { return cs.symbol }
func (cs *CandleStore) Timeframe() string     { return cs.timeframe }

func (cs *CandleStore) AddOrUpdate(t int64, o, h, l, c, v decimal.Decimal, numTrades int64) bool {
	cs.mu.Lock()
	defer cs.mu.Unlock()

	if len(cs.candles) == 0 {
		cs.appendCandle(t, o, h, l, c, v, numTrades, false)
		cs.updateLastLocked(t, o, h, l, c, v, numTrades)
		return true
	}

	last := &cs.candles[len(cs.candles)-1]
	if last.Time == t {
		last.High = h
		last.Low = l
		last.Close = c
		last.Volume = v
		last.NumTrades = numTrades
		cs.updateLastLocked(t, o, h, l, c, v, numTrades)
		return false
	}

	cs.closeLast()
	cs.appendCandle(t, o, h, l, c, v, numTrades, false)
	cs.updateLastLocked(t, o, h, l, c, v, numTrades)
	return true
}

func (cs *CandleStore) AddCandle(c types.Candle) {
	cs.mu.Lock()
	defer cs.mu.Unlock()

	if len(cs.candles) > 0 && cs.candles[len(cs.candles)-1].Time == c.Time {
		cs.candles[len(cs.candles)-1] = c
		cs.last.Store(&cs.candles[len(cs.candles)-1])
		return
	}

	if len(cs.candles) >= maxCandleHistory {
		cs.candles = cs.candles[1:]
	}
	cs.candles = append(cs.candles, c)
	cs.last.Store(&cs.candles[len(cs.candles)-1])
}

func (cs *CandleStore) appendCandle(t int64, o, h, l, c, v decimal.Decimal, numTrades int64, closed bool) {
	ct := types.Candle{
		Symbol:    cs.symbol,
		Time:      t,
		Open:      o,
		High:      h,
		Low:       l,
		Close:     c,
		Volume:    v,
		CloseTime: t + tfToMillis(cs.timeframe) - 1,
		IsClosed:  closed,
		NumTrades: numTrades,
	}
	cs.candles = append(cs.candles, ct)
}

func (cs *CandleStore) updateLastLocked(t int64, o, h, l, c, v decimal.Decimal, numTrades int64) {
	ct := types.Candle{
		Symbol:    cs.symbol,
		Time:      t,
		Open:      o,
		High:      h,
		Low:       l,
		Close:     c,
		Volume:    v,
		CloseTime: t + tfToMillis(cs.timeframe) - 1,
		IsClosed:  false,
		NumTrades: numTrades,
	}
	cs.last.Store(&ct)
}

func (cs *CandleStore) closeLast() {
	if len(cs.candles) > 0 {
		cs.candles[len(cs.candles)-1].IsClosed = true
	}
}

func (cs *CandleStore) GetAll() []types.Candle {
	cs.mu.RLock()
	defer cs.mu.RUnlock()
	out := make([]types.Candle, len(cs.candles))
	copy(out, cs.candles)
	return out
}

func (cs *CandleStore) GetLastN(n int) []types.Candle {
	cs.mu.RLock()
	defer cs.mu.RUnlock()
	if n >= len(cs.candles) {
		out := make([]types.Candle, len(cs.candles))
		copy(out, cs.candles)
		return out
	}
	out := make([]types.Candle, n)
	copy(out, cs.candles[len(cs.candles)-n:])
	return out
}

func (cs *CandleStore) GetLast() *types.Candle {
	return cs.last.Load()
}

func tfToMillis(tf string) int64 {
	switch tf {
	case "1m":
		return 60_000
	case "5m":
		return 300_000
	case "15m":
		return 900_000
	case "30m":
		return 1_800_000
	case "1h":
		return 3_600_000
	case "2h":
		return 7_200_000
	case "4h":
		return 14_400_000
	case "6h":
		return 21_600_000
	case "12h":
		return 43_200_000
	case "1d":
		return 86_400_000
	case "3d":
		return 259_200_000
	case "1w":
		return 604_800_000
	default:
		return 60_000
	}
}

type MarketData struct {
	symbol types.Symbol
	mu     sync.RWMutex
	ticker atomic.Pointer[types.Ticker]
	ob     *orderbook.Book
	tradeCounter atomic.Int64
}

func NewMarketData(symbol types.Symbol, obDepth int) *MarketData {
	md := &MarketData{symbol: symbol}
	md.ob = orderbook.New(symbol, obDepth)
	return md
}

func (m *MarketData) Symbol() types.Symbol { return m.symbol }

func (m *MarketData) Orderbook() *orderbook.Book { return m.ob }

func (m *MarketData) UpdateTicker(t *types.Ticker) {
	m.ticker.Store(t)
}

func (m *MarketData) Ticker() *types.Ticker {
	return m.ticker.Load()
}

func (m *MarketData) IncTradeCount() int64 {
	return m.tradeCounter.Add(1)
}

type MultiMarketManager struct {
	mu     sync.RWMutex
	data   map[types.Symbol]*MarketData
	tickers map[types.Symbol]*types.Ticker
	obSnap atomic.Value
}

func NewMultiMarketManager() *MultiMarketManager {
	return &MultiMarketManager{
		data:    make(map[types.Symbol]*MarketData),
		tickers: make(map[types.Symbol]*types.Ticker),
	}
}

func (mm *MultiMarketManager) Register(symbol types.Symbol, obDepth int) *MarketData {
	mm.mu.Lock()
	defer mm.mu.Unlock()

	if md, ok := mm.data[symbol]; ok {
		return md
	}
	md := NewMarketData(symbol, obDepth)
	mm.data[symbol] = md
	return md
}

func (mm *MultiMarketManager) Get(symbol types.Symbol) *MarketData {
	mm.mu.RLock()
	defer mm.mu.RUnlock()
	return mm.data[symbol]
}

func (mm *MultiMarketManager) All() []*MarketData {
	mm.mu.RLock()
	defer mm.mu.RUnlock()
	out := make([]*MarketData, 0, len(mm.data))
	for _, v := range mm.data {
		out = append(out, v)
	}
	return out
}

func (mm *MultiMarketManager) UpdateTicker(t *types.Ticker) {
	mm.mu.Lock()
	mm.tickers[t.Symbol] = t
	mm.mu.Unlock()

	if md := mm.Get(t.Symbol); md != nil {
		md.UpdateTicker(t)
	}
}

func (mm *MultiMarketManager) Ticker(symbol types.Symbol) *types.Ticker {
	mm.mu.RLock()
	defer mm.mu.RUnlock()
	return mm.tickers[symbol]
}

func (mm *MultiMarketManager) AllTickers() []*types.Ticker {
	mm.mu.RLock()
	defer mm.mu.RUnlock()
	out := make([]*types.Ticker, 0, len(mm.tickers))
	for _, t := range mm.tickers {
		out = append(out, t)
	}
	return out
}

type CandleManager struct {
	mu      sync.RWMutex
	symbol  types.Symbol
	stores  map[string]*CandleStore
}

func NewCandleManager(symbol types.Symbol) *CandleManager {
	return &CandleManager{
		symbol: symbol,
		stores: make(map[string]*CandleStore),
	}
}

func (cm *CandleManager) RegisterTimeframe(tf string) *CandleStore {
	cm.mu.Lock()
	defer cm.mu.Unlock()

	if cs, ok := cm.stores[tf]; ok {
		return cs
	}
	cs := NewCandleStore(cm.symbol, tf)
	cm.stores[tf] = cs
	return cs
}

func (cm *CandleManager) Get(tf string) *CandleStore {
	cm.mu.RLock()
	defer cm.mu.RUnlock()
	return cm.stores[tf]
}

func (cm *CandleManager) AllTimeframes() []string {
	cm.mu.RLock()
	defer cm.mu.RUnlock()
	out := make([]string, 0, len(cm.stores))
	for tf := range cm.stores {
		out = append(out, tf)
	}
	return out
}

func (cm *CandleManager) GetAll() []*CandleStore {
	cm.mu.RLock()
	defer cm.mu.RUnlock()
	out := make([]*CandleStore, 0, len(cm.stores))
	for _, cs := range cm.stores {
		out = append(out, cs)
	}
	return out
}

func ParseFloat(s string) decimal.Decimal {
	d, _ := decimal.NewFromString(s)
	return d
}

func GetCurrentTimestamp() int64 {
	return time.Now().UnixMilli()
}