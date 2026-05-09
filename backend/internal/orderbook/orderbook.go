package orderbook

import (
	"sync"
	"sync/atomic"
	"time"

	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type Level struct {
	Price decimal.Decimal
	Qty   decimal.Decimal
}

type Book struct {
	symbol   types.Symbol
	mu       sync.RWMutex
	bids     []Level
	asks     []Level
	lastUID  atomic.Int64
	synced   atomic.Bool
	seq      atomic.Int64
}

func New(symbol types.Symbol, depth int) *Book {
	return &Book{
		symbol: symbol,
		bids:   make([]Level, 0, depth),
		asks:   make([]Level, 0, depth),
	}
}

func (b *Book) Symbol() types.Symbol { return b.symbol }

func (b *Book) Bids() []Level {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return b.bids
}

func (b *Book) Asks() []Level {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return b.asks
}

func (b *Book) BestBid() (decimal.Decimal, decimal.Decimal) {
	b.mu.RLock()
	defer b.mu.RUnlock()
	if len(b.bids) == 0 {
		return decimal.Zero, decimal.Zero
	}
	return b.bids[0].Price, b.bids[0].Qty
}

func (b *Book) BestAsk() (decimal.Decimal, decimal.Decimal) {
	b.mu.RLock()
	defer b.mu.RUnlock()
	if len(b.asks) == 0 {
		return decimal.Zero, decimal.Zero
	}
	return b.asks[0].Price, b.asks[0].Qty
}

func (b *Book) Spread() decimal.Decimal {
	bid, _ := b.BestBid()
	ask, _ := b.BestAsk()
	if bid.IsZero() || ask.IsZero() {
		return decimal.Zero
	}
	return ask.Sub(bid)
}

func (b *Book) MidPrice() decimal.Decimal {
	bid, _ := b.BestBid()
	ask, _ := b.BestAsk()
	if bid.IsZero() || ask.IsZero() {
		return decimal.Zero
	}
	return bid.Add(ask).Div(decimal.NewFromInt(2))
}

func (b *Book) IsSynced() bool { return b.synced.Load() }

func (b *Book) SetSynced(s bool) { b.synced.Store(s) }

func (b *Book) LastUpdateID() int64 { return b.lastUID.Load() }

func (b *Book) SetLastUpdateID(uid int64) { b.lastUID.Store(uid) }

func (b *Book) ApplySnapshot(lastUpdateID int64, bids, asks [][]interface{}) error {
	b.mu.Lock()
	defer b.mu.Unlock()

	for _, level := range bids {
		price, err := toDecimal(level[0])
		if err != nil {
			continue
		}
		qty, _ := toDecimal(level[1])
		b.bids = append(b.bids, Level{Price: price, Qty: qty})
	}

	for _, level := range asks {
		price, err := toDecimal(level[0])
		if err != nil {
			continue
		}
		qty, _ := toDecimal(level[1])
		b.asks = append(b.asks, Level{Price: price, Qty: qty})
	}

	sortLevels(b.bids, true)
	sortLevels(b.asks, false)

	b.lastUID.Store(lastUpdateID)
	b.synced.Store(true)
	b.seq.Add(1)

	return nil
}

func (b *Book) ApplyUpdate(u *DepthUpdate) error {
	b.mu.Lock()
	defer b.mu.Unlock()

	uFinal := u.FinalUpdateID
	uFirst := u.FirstUpdateID

	if !b.synced.Load() {
		if uFirst <= b.lastUID.Load() && b.lastUID.Load() <= uFinal {
			b.synced.Store(true)
		} else {
			return nil
		}
	} else {
		if u.PreFinalUpdateID != 0 && u.PreFinalUpdateID != b.lastUID.Load() {
			return ErrSequenceBroken
		}
	}

	if uFinal <= b.lastUID.Load() {
		return nil
	}

	applyLevels(b.bids, u.Bids, true)
	applyLevels(b.asks, u.Asks, false)

	if len(b.bids) > maxDepth {
		b.bids = b.bids[:maxDepth]
	}
	if len(b.asks) > maxDepth {
		b.asks = b.asks[:maxDepth]
	}

	b.lastUID.Store(uFinal)
	b.seq.Add(1)

	return nil
}

func (b *Book) GetLevels(n int) (bids, asks [][]float64) {
	b.mu.RLock()
	defer b.mu.RUnlock()

	bids = make([][]float64, 0, min(n, len(b.bids)))
	for i := 0; i < min(n, len(b.bids)); i++ {
		bids = append(bids, []float64{
			float64FromDecimal(b.bids[i].Price),
			float64FromDecimal(b.bids[i].Qty),
		})
	}

	asks = make([][]float64, 0, min(n, len(b.asks)))
	for i := 0; i < min(n, len(b.asks)); i++ {
		asks = append(asks, []float64{
			float64FromDecimal(b.asks[i].Price),
			float64FromDecimal(b.asks[i].Qty),
		})
	}

	return
}

func (b *Book) Seq() int64 { return b.seq.Load() }

func (b *Book) ToPayload(depth int) *types.WSOrderbookPayload {
	bids, asks := b.GetLevels(depth)
	return &types.WSOrderbookPayload{
		Symbol:     b.symbol.String(),
		Bids:       bids,
		Asks:       asks,
		LastUpdate: b.lastUID.Load(),
		ServerTime: time.Now().UnixMilli(),
	}
}

func applyLevels(levels []Level, updates [][]interface{}, isBid bool) {
	for _, u := range updates {
		price, err := toDecimal(u[0])
		if err != nil {
			continue
		}
		qty, _ := toDecimal(u[1])
		if qty.IsZero() {
			removeLevel(levels, price)
			continue
		}
		idx := findLevelIdx(levels, price, isBid)
		if idx < len(levels) && levels[idx].Price.Equal(price) {
			levels[idx].Qty = qty
		} else {
			newLevel := Level{Price: price, Qty: qty}
			if idx < len(levels) {
				levels = append(levels[:idx], append([]Level{newLevel}, levels[idx:]...)...)
			} else {
				levels = append(levels, newLevel)
			}
		}
	}
}

func removeLevel(levels []Level, price decimal.Decimal) {
	for i, l := range levels {
		if l.Price.Equal(price) {
			copy(levels[i:], levels[i+1:])
			levels = levels[:len(levels)-1]
			return
		}
	}
}

func findLevelIdx(levels []Level, price decimal.Decimal, isBid bool) int {
	for i, l := range levels {
		if isBid {
			if l.Price.LessThan(price) {
				return i
			}
		} else {
			if l.Price.GreaterThan(price) {
				return i
			}
		}
	}
	return len(levels)
}

func sortLevels(levels []Level, ascending bool) {
	for i := 0; i < len(levels); i++ {
		for j := i + 1; j < len(levels); j++ {
			if ascending {
				if levels[j].Price.GreaterThan(levels[i].Price) {
					levels[i], levels[j] = levels[j], levels[i]
				}
			} else {
				if levels[j].Price.LessThan(levels[i].Price) {
					levels[i], levels[j] = levels[j], levels[i]
				}
			}
		}
	}
}

func toDecimal(v interface{}) (decimal.Decimal, error) {
	switch val := v.(type) {
	case float64:
		return decimal.NewFromFloat(val), nil
	case string:
		return decimal.NewFromString(val)
	case int:
		return decimal.NewFromInt(int64(val)), nil
	case int64:
		return decimal.NewFromInt(val), nil
	}
	return decimal.Zero, nil
}

func float64FromDecimal(d decimal.Decimal) float64 {
	f, _ := d.Float64()
	return f
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}

const maxDepth = 500

type DepthUpdate struct {
	LastUpdateID      int64
	FirstUpdateID     int64
	PreFinalUpdateID  int64
	FinalUpdateID     int64
	Bids              [][]interface{}
	Asks              [][]interface{}
}

var ErrSequenceBroken = &OrderbookError{"sequence broken, need resync"}

type OrderbookError struct {
	msg string
}

func (e *OrderbookError) Error() string { return e.msg }

func IsSequenceError(err error) bool {
	_, ok := err.(*OrderbookError)
	return ok
}