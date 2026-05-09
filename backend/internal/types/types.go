package types

import (
	"time"

	"github.com/shopspring/decimal"
)

type Symbol string

func (s Symbol) String() string { return string(s) }

func (s Symbol) Lower() string {
	return toLower(string(s))
}

func toLower(s string) string {
	b := make([]byte, len(s))
	for i := 0; i < len(s); i++ {
		c := s[i]
		if c >= 'A' && c <= 'Z' {
			c += 'a' - 'A'
		}
		b[i] = c
	}
	return string(b)
}

type OrderSide string

const (
	OrderSideBuy  OrderSide = "BUY"
	OrderSideSell OrderSide = "SELL"
)

type OrderType string

const (
	OrderTypeMarket OrderType = "MARKET"
	OrderTypeLimit  OrderType = "LIMIT"
	OrderTypeStop    OrderType = "STOP"
	OrderTypeStopLimit OrderType = "STOP_LIMIT"
)

type OrderStatus string

const (
	OrderStatusNew       OrderStatus = "NEW"
	OrderStatusPartially OrderStatus = "PARTIALLY_FILLED"
	OrderStatusFilled    OrderStatus = "FILLED"
	OrderStatusCancelled OrderStatus = "CANCELED"
	OrderStatusRejected  OrderStatus = "REJECTED"
	OrderStatusExpired   OrderStatus = "EXPIRED"
)

type PositionSide string

const (
	PositionSideLong  PositionSide = "LONG"
	PositionSideShort PositionSide = "SHORT"
	PositionSideBoth  PositionSide = "BOTH"
)

type TimeInForce string

const (
	TimeInForceGTC TimeInForce = "GTC"
	TimeInForceIOC TimeInForce = "IOC"
	TimeInForceFOK TimeInForce = "FOK"
)

type Ticker struct {
	Symbol       Symbol          `json:"symbol"`
	BidPrice     decimal.Decimal `json:"bidPrice"`
	BidQty       decimal.Decimal `json:"bidQty"`
	AskPrice     decimal.Decimal `json:"askPrice"`
	AskQty       decimal.Decimal `json:"askQty"`
	LastPrice    decimal.Decimal `json:"lastPrice"`
	LastQty      decimal.Decimal `json:"lastQty"`
	Volume24h    decimal.Decimal `json:"volume24h"`
	QuoteVolume  decimal.Decimal `json:"quoteVolume"`
	High24h      decimal.Decimal `json:"high24h"`
	Low24h       decimal.Decimal `json:"low24h"`
	OpenPrice    decimal.Decimal `json:"openPrice"`
	PriceChange  decimal.Decimal `json:"priceChange"`
	PriceChgPct  decimal.Decimal `json:"priceChgPct"`
	OpenTime     int64           `json:"openTime"`
	CloseTime    int64           `json:"closeTime"`
	ServerTime   int64           `json:"serverTime"`
}

type Trade struct {
	Symbol          Symbol          `json:"symbol"`
	ID              int64           `json:"id"`
	Price           decimal.Decimal `json:"price"`
	Qty             decimal.Decimal `json:"qty"`
	QuoteQty        decimal.Decimal `json:"quoteQty"`
	Time            int64           `json:"time"`
	IsBuyerMaker     bool            `json:"isBuyerMaker"`
	IsBestMatch      bool            `json:"isBestMatch"`
}

type OrderbookLevel struct {
	Price decimal.Decimal `json:"price"`
	Qty   decimal.Decimal `json:"qty"`
}

type Orderbook struct {
	Symbol     Symbol           `json:"symbol"`
	Bids       []OrderbookLevel `json:"bids"`
	Asks       []OrderbookLevel `json:"asks"`
	LastUpdate int64            `json:"lastUpdate"`
	ServerTime int64            `json:"serverTime"`
}

type Candle struct {
	Symbol    Symbol          `json:"symbol"`
	Time      int64           `json:"time"`
	Open      decimal.Decimal `json:"open"`
	High      decimal.Decimal `json:"high"`
	Low       decimal.Decimal `json:"low"`
	Close     decimal.Decimal `json:"close"`
	Volume    decimal.Decimal `json:"volume"`
	CloseTime int64           `json:"closeTime"`
	IsClosed  bool            `json:"isClosed"`
	NumTrades int64           `json:"numTrades"`
}

type Order struct {
	Symbol        Symbol          `json:"symbol"`
	OrderID       int64           `json:"orderId"`
	ClientOrderID string          `json:"clientOrderId"`
	Side          OrderSide       `json:"side"`
	Type          OrderType       `json:"type"`
	Status        OrderStatus     `json:"status"`
	Price         decimal.Decimal `json:"price"`
	StopPrice     decimal.Decimal `json:"stopPrice"`
	Qty           decimal.Decimal `json:"qty"`
	ExecutedQty   decimal.Decimal `json:"executedQty"`
	AvgPrice      decimal.Decimal `json:"avgPrice"`
	TimeInForce   TimeInForce     `json:"timeInForce"`
	CreateTime    int64           `json:"createTime"`
	UpdateTime    int64           `json:"updateTime"`
}

type Position struct {
	Symbol      Symbol          `json:"symbol"`
	Side        PositionSide    `json:"side"`
	Qty         decimal.Decimal `json:"qty"`
	EntryPrice  decimal.Decimal `json:"entryPrice"`
	MarkPrice   decimal.Decimal `json:"markPrice"`
	LiqPrice    decimal.Decimal `json:"liqPrice"`
	PnL         decimal.Decimal `json:"pnl"`
	PnLPct      decimal.Decimal `json:"pnlPct"`
	Leverage    int             `json:"leverage"`
	OpenTime    int64           `json:"openTime"`
}

type Fill struct {
	Symbol        Symbol          `json:"symbol"`
	OrderID       int64           `json:"orderId"`
	FillID        int64           `json:"fillId"`
	Price         decimal.Decimal `json:"price"`
	Qty           decimal.Decimal `json:"qty"`
	QuoteQty      decimal.Decimal `json:"quoteQty"`
	Commission    decimal.Decimal `json:"commission"`
	CommissionAsset Symbol        `json:"commissionAsset"`
	TradeTime     int64           `json:"tradeTime"`
}

type Account struct {
	Positions []Position `json:"positions"`
	Balances  []Balance   `json:"balances"`
	UpdateTime int64       `json:"updateTime"`
}

type Balance struct {
	Asset  string          `json:"asset"`
	Free   decimal.Decimal `json:"free"`
	Locked decimal.Decimal `json:"locked"`
}

// WebSocket message types for frontend communication

type WSMessageType string

const (
	WSTypeTicker    WSMessageType = "ticker"
	WSTypeOrderbook  WSMessageType = "orderbook"
	WSTypeTrade      WSMessageType = "trade"
	WSTypeCandle     WSMessageType = "candle"
	WSTypePosition   WSMessageType = "position"
	WSTypeOrder      WSMessageType = "order"
	WSTypeFill       WSMessageType = "fill"
	WSTypeAccount    WSMessageType = "account"
	WSTypeStrategy   WSMessageType = "strategy"
	WSTypeSignal     WSMessageType = "signal"
	WSTypeError      WSMessageType = "error"
	WSTypePing       WSMessageType = "ping"
	WSTypePong       WSMessageType = "pong"
	WSTypeSubscribe  WSMessageType = "subscribe"
	WSTypeUnsubscribe WSMessageType = "unsubscribe"
)

type WSMessage struct {
	Type  WSMessageType `json:"type"`
	Symbol Symbol       `json:"symbol,omitempty"`
	Data  interface{}  `json:"data,omitempty"`
	Time  int64         `json:"time"`
}

type WSTickerPayload struct {
	Symbol       string  `json:"symbol"`
	BidPrice     float64 `json:"bidPrice"`
	BidQty       float64 `json:"bidQty"`
	AskPrice     float64 `json:"askPrice"`
	AskQty       float64 `json:"askQty"`
	LastPrice    float64 `json:"lastPrice"`
	Volume24h    float64 `json:"volume24h"`
	QuoteVolume  float64 `json:"quoteVolume"`
	High24h      float64 `json:"high24h"`
	Low24h       float64 `json:"low24h"`
	PriceChgPct  float64 `json:"priceChgPct"`
	ServerTime   int64   `json:"serverTime"`
}

type WSOrderbookPayload struct {
	Symbol     string          `json:"symbol"`
	Bids       [][]float64     `json:"bids"`
	Asks       [][]float64     `json:"asks"`
	LastUpdate int64           `json:"lastUpdate"`
	ServerTime int64           `json:"serverTime"`
}

type WSCandlePayload struct {
	Symbol    string  `json:"symbol"`
	TF        string  `json:"tf"`
	Time      int64   `json:"time"`
	Open      float64 `json:"open"`
	High      float64 `json:"high"`
	Low       float64 `json:"low"`
	Close     float64 `json:"close"`
	Volume    float64 `json:"volume"`
	CloseTime int64   `json:"closeTime"`
	IsClosed  bool    `json:"isClosed"`
}

type WSOrderPayload struct {
	OrderID       int64   `json:"orderId"`
	ClientOrderID string  `json:"clientOrderId"`
	Symbol        string  `json:"symbol"`
	Side          string  `json:"side"`
	Type          string  `json:"type"`
	Status        string  `json:"status"`
	Price         float64 `json:"price"`
	StopPrice     float64 `json:"stopPrice"`
	Qty           float64 `json:"qty"`
	ExecutedQty   float64 `json:"executedQty"`
	AvgPrice      float64 `json:"avgPrice"`
	CreateTime    int64   `json:"createTime"`
	UpdateTime    int64   `json:"updateTime"`
}

type WSPositionPayload struct {
	Symbol     string  `json:"symbol"`
	Side       string  `json:"side"`
	Qty        float64 `json:"qty"`
	EntryPrice float64 `json:"entryPrice"`
	MarkPrice  float64 `json:"markPrice"`
	PnL        float64 `json:"pnl"`
	PnLPct     float64 `json:"pnlPct"`
	Leverage   int     `json:"leverage"`
}

type WSStrategyPayload struct {
	ID       string  `json:"id"`
	Name     string  `json:"name"`
	Status   string  `json:"status"`
	Symbol   string  `json:"symbol"`
	Params   map[string]float64 `json:"params"`
	PnL      float64 `json:"pnl"`
	Trades   int     `json:"trades"`
	WinRate  float64 `json:"winRate"`
}

// Algo types

type StrategyStatus string

const (
	StrategyStatusPending  StrategyStatus = "PENDING"
	StrategyStatusRunning StrategyStatus = "RUNNING"
	StrategyStatusPaused  StrategyStatus = "PAUSED"
	StrategyStatusStopped StrategyStatus = "STOPPED"
	StrategyStatusError   StrategyStatus = "ERROR"
)

type WSTradePayload struct {
	Symbol       string `json:"symbol"`
	ID           int64  `json:"id"`
	Price        float64 `json:"price"`
	Qty          float64 `json:"qty"`
	Time         int64  `json:"time"`
	IsBuyerMaker bool   `json:"isBuyerMaker"`
}

type StrategyRow struct {
	ID           string          `json:"id"`
	Name         string          `json:"name"`
	StrategyType string          `json:"strategyType"`
	Symbol       string          `json:"symbol"`
	Params       map[string]float64 `json:"params"`
	Status       StrategyStatus  `json:"status"`
	PnL          decimal.Decimal `json:"pnl"`
	TradesCount  int             `json:"tradesCount"`
	WinCount     int             `json:"winCount"`
	CreatedAt    int64           `json:"createdAt"`
}

type WsTickerPayload struct {
	Symbol       string `json:"s"`
	BidPrice     string `json:"b"`
	BidQty       string `json:"B"`
	AskPrice     string `json:"a"`
	AskQty       string `json:"A"`
	LastPrice    string `json:"c"`
	Volume       string `json:"v"`
	QuoteVolume  string `json:"q"`
	HighPrice    string `json:"h"`
	LowPrice     string `json:"l"`
	OpenPrice    string `json:"o"`
	PriceChgPct  string `json:"P"`
	ServerTime   int64  `json:"E"`
}

func (t WsTickerPayload) ToPayload() *WSTickerPayload {
	return &WSTickerPayload{
		Symbol:     t.Symbol,
		BidPrice:   parseF(t.BidPrice),
		BidQty:     parseF(t.BidQty),
		AskPrice:   parseF(t.AskPrice),
		AskQty:     parseF(t.AskQty),
		LastPrice:  parseF(t.LastPrice),
		Volume:     parseF(t.Volume),
		QuoteVolume: parseF(t.QuoteVolume),
		High24h:    parseF(t.HighPrice),
		Low24h:     parseF(t.LowPrice),
		PriceChgPct: parseF(t.PriceChgPct),
		ServerTime: t.ServerTime,
	}
}

type DepthUpdatePayload struct {
	EventType       string     `json:"e"`
	EventTime       int64      `json:"E"`
	Symbol          string     `json:"s"`
	FirstUpdateID   int64      `json:"U"`
	FinalUpdateID   int64      `json:"u"`
	PreFinalUpdateID int64     `json:"pu"`
	Bids            [][]string `json:"b"`
	Asks            [][]string `json:"a"`
}

type StreamPayload struct {
	Stream string          `json:"stream"`
	Data   json.RawMessage `json:"data"`
}

func parseF(s string) float64 {
	f, _ := strconv.ParseFloat(s, 64)
	return f
}