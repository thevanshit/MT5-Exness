package binance

import (
	"context"
	"encoding/json"
	"strconv"
	"strings"
	"time"

	"github.com/gorilla/websocket"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
)

const (
	pingInterval = 20 * time.Second
	pongTimeout  = 60 * time.Second
)

type BinanceWS struct {
	client       *WSClient
	hub          *WSHub
	symbols      []string
	ctx          context.Context
	cancel       context.CancelFunc
	onTicker     func(*types.WSTickerPayload)
	onDepth      func(string, *DepthUpdate)
	onKline      func(string, *KlinePayload)
	onTrade      func(*types.WSTradePayload)
}

type KlinePayload struct {
	Symbol    string  `json:"symbol"`
	TF        string  `json:"tf"`
	Time      int64   `json:"t"`
	Open      float64 `json:"o"`
	High      float64 `json:"h"`
	Low       float64 `json:"l"`
	Close     float64 `json:"c"`
	Volume    float64 `json:"v"`
	CloseTime int64   `json:"T"`
	IsClosed  bool    `json:"x"`
}

func NewBinanceWS(hub *WSHub) *BinanceWS {
	return &BinanceWS{hub: hub}
}

func (b *BinanceWS) Connect(ctx context.Context, symbols []string) error {
	b.ctx, b.cancel = context.WithCancel(ctx)
	b.symbols = symbols

	streams := make([]string, 0)
	for _, s := range symbols {
		sl := strings.ToLower(s)
		streams = append(streams,
			sl+"@ticker@100ms",
			sl+"@depth20@100ms",
			sl+"@kline_1m@1000ms",
			sl+"@trade@100ms",
		)
	}
	url := "wss://stream.binance.com:9443/stream?streams=" + strings.Join(streams, "/")

	b.client = NewWSClient(url, 3*time.Second, 10)
	return b.client.Connect(b.ctx, b.handleMessage, b.handleClose)
}

func (b *BinanceWS) reconnectLoop() {
	attempt := 0
	for {
		select {
		case <-b.ctx.Done():
			return
		case <-time.After(time.Duration(attempt+1)*3*time.Second):
			attempt++
			if attempt > 10 {
				logger.Error().Msg("ws max reconnects reached")
				return
			}
			logger.Warn().Int("attempt", attempt).Msg("ws reconnecting to binance")
			if err := b.Connect(b.ctx, b.symbols); err != nil {
				logger.Error().Err(err).Msg("ws reconnect failed")
				continue
			}
			logger.Info().Msg("ws reconnected")
			return
		}
	}
}

func (b *BinanceWS) handleClose() {
	logger.Warn().Msg("ws connection closed, reconnecting")
	b.cancel()
	b.reconnectLoop()
}

func (b *BinanceWS) handleMessage(data []byte) {
	var wrapper StreamPayload
	if err := json.Unmarshal(data, &wrapper); err != nil {
		return
	}

	symbol := extractSymbol(wrapper.Stream)
	eventType := extractEventType(wrapper.Stream)

	switch eventType {
	case "ticker":
		b.handleTicker(symbol, wrapper.Data)
	case "depth20":
		b.handleDepth(symbol, wrapper.Data)
	case "kline_1m":
		b.handleKline(symbol, wrapper.Data)
	case "trade":
		b.handleTrade(symbol, wrapper.Data)
	}
}

func (b *BinanceWS) handleTicker(symbol string, data json.RawMessage) {
	var t WsTickerPayload
	if err := json.Unmarshal(data, &t); err != nil {
		return
	}
	payload := t.toPayload()

	if b.onTicker != nil {
		b.onTicker(payload)
	}

	msg := types.WSMessage{
		Type:  types.WSTypeTicker,
		Symbol: types.Symbol(symbol),
		Data:  payload,
		Time:  time.Now().UnixMilli(),
	}
	b.hub.BroadcastToSymbol(symbol, mustMarshal(msg))
}

func (b *BinanceWS) handleDepth(symbol string, data json.RawMessage) {
	var du DepthUpdate
	if err := json.Unmarshal(data, &du); err != nil {
		return
	}

	if b.onDepth != nil {
		b.onDepth(symbol, &du)
	}

	bids := make([][]float64, len(du.Bids))
	for i, b := range du.Bids {
		bids[i] = []float64{parseF(b[0]), parseF(b[1])}
	}
	asks := make([][]float64, len(du.Asks))
	for i, a := range du.Asks {
		asks[i] = []float64{parseF(a[0]), parseF(a[1])}
	}
	payload := &types.WSOrderbookPayload{
		Symbol:     symbol,
		Bids:       bids,
		Asks:       asks,
		LastUpdate: du.FinalUpdateID,
		ServerTime: du.EventTime,
	}

	msg := types.WSMessage{
		Type:  types.WSTypeOrderbook,
		Symbol: types.Symbol(symbol),
		Data:  payload,
		Time:  time.Now().UnixMilli(),
	}
	b.hub.BroadcastToSymbol(symbol, mustMarshal(msg))
}

func (b *BinanceWS) handleKline(symbol string, data json.RawMessage) {
	var kline struct {
		Symbol string `json:"s"`
		Kline  struct {
			OpenTime  int64   `json:"t"`
			Open      float64 `json:"o"`
			High      float64 `json:"h"`
			Low       float64 `json:"l"`
			Close     float64 `json:"c"`
			Volume    float64 `json:"v"`
			CloseTime int64   `json:"T"`
			IsClosed  bool    `json:"x"`
		} `json:"k"`
	}
	if err := json.Unmarshal(data, &kline); err != nil {
		return
	}

	payload := &types.WSCandlePayload{
		Symbol:    symbol,
		TF:        "1m",
		Time:      kline.Kline.OpenTime,
		Open:      kline.Kline.Open,
		High:      kline.Kline.High,
		Low:       kline.Kline.Low,
		Close:     kline.Kline.Close,
		Volume:    kline.Kline.Volume,
		CloseTime: kline.Kline.CloseTime,
		IsClosed:  kline.Kline.IsClosed,
	}

	if b.onKline != nil {
		b.onKline(symbol, payload)
	}

	msg := types.WSMessage{
		Type:  types.WSTypeCandle,
		Symbol: types.Symbol(symbol),
		Data:  payload,
		Time:  time.Now().UnixMilli(),
	}
	b.hub.BroadcastToSymbol(symbol, mustMarshal(msg))
}

func (b *BinanceWS) handleTrade(symbol string, data json.RawMessage) {
	var t struct {
		Symbol   string `json:"s"`
		ID       int64  `json:"t"`
		Price    string `json:"p"`
		Qty      string `json:"q"`
		Time     int64  `json:"T"`
		IsBuyerMaker bool `json:"m"`
	}
	if err := json.Unmarshal(data, &t); err != nil {
		return
	}

	payload := &types.WSTradePayload{
		Symbol:      symbol,
		ID:          t.ID,
		Price:       parseF(t.Price),
		Qty:         parseF(t.Qty),
		Time:        t.Time,
		IsBuyerMaker: t.IsBuyerMaker,
	}

	if b.onTrade != nil {
		b.onTrade(payload)
	}

	msg := types.WSMessage{
		Type:  types.WSTypeTrade,
		Symbol: types.Symbol(symbol),
		Data:  payload,
		Time:  time.Now().UnixMilli(),
	}
	b.hub.BroadcastToSymbol(symbol, mustMarshal(msg))
}

func extractSymbol(stream string) string {
	parts := strings.Split(stream, "@")
	if len(parts) > 0 {
		return strings.ToUpper(parts[0])
	}
	return ""
}

func extractEventType(stream string) string {
	parts := strings.Split(stream, "@")
	if len(parts) > 1 {
		return strings.Join(parts[1:], "_")
	}
	return ""
}

func parseF(s string) float64 {
	f, _ := strconv.ParseFloat(s, 64)
	return f
}

func (b *BinanceWS) Close() {
	if b.client != nil {
		b.client.Close()
	}
	if b.cancel != nil {
		b.cancel()
	}
}

type UserDataWS struct {
	client    *WSClient
	listenKey string
	ctx       context.Context
	cancel    context.CancelFunc
	onOrder   func(*UserOrderEvent)
	onBalance func([]BalanceUpdate)
	onTrade   func(*UserTradeEvent)
}

type UserOrderEvent struct {
	Symbol        string  `json:"s"`
	ClientOrderID string  `json:"c"`
	Side          string  `json:"S"`
	Type          string  `json:"o"`
	Status        string  `json:"X"`
	Qty           float64 `json:"q"`
	Price         float64 `json:"p"`
	StopPrice     float64 `json:"P"`
	ExecutedQty   float64 `json:"l"`
	AvgPrice      float64 `json:"L"`
	Commission    float64 `json:"n"`
	CommissionAsset string `json:"N"`
	UpdateTime    int64   `json:"u"`
	IsMaker       bool    `json:"m"`
}

type UserTradeEvent struct {
	Symbol        string  `json:"s"`
	ClientOrderID string  `json:"c"`
	OrderID       int64   `json:"o"`
	Side          string  `json:"S"`
	Price         float64 `json:"p"`
	Qty           float64 `json:"q"`
	QuoteQty      float64 `json:"T"`
	Fee           float64 `json:"n"`
	FeeAsset      string  `json:"N"`
	IsMaker       bool    `json:"m"`
	TradeTime     int64   `json:"T"`
	TradeID       int64   `json:"t"`
}

type BalanceUpdate struct {
	Asset string  `json:"a"`
	Free  float64 `json:"f"`
	Locked float64 `json:"l"`
}

func NewUserDataWS() *UserDataWS {
	return &UserDataWS{}
}

func (u *UserDataWS) Connect(ctx context.Context, listenKey string) error {
	u.ctx, u.cancel = context.WithCancel(ctx)
	u.listenKey = listenKey
	url := "wss://stream.binance.com:9443/stream?listenKey=" + listenKey
	u.client = NewWSClient(url, 30*time.Second, 3)
	return u.client.Connect(u.ctx, u.handleMessage, func() {
		go u.renewAndReconnect(ctx)
	})
}

func (u *UserDataWS) renewAndReconnect(ctx context.Context) {
	ticker := time.NewTicker(55 * time.Minute)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
			// Renew listen key
			logger.Debug().Msg("renewing user data stream listen key")
		}
	}
}

func (u *UserDataWS) handleMessage(data []byte) {
	var wrapper StreamPayload
	if err := json.Unmarshal(data, &wrapper); err != nil {
		return
	}

	var event struct {
		Event string `json:"e"`
	}
	if json.Unmarshal(wrapper.Data, &event) != nil {
		return
	}

	switch event.Event {
	case "executionReport":
		var e UserOrderEvent
		if json.Unmarshal(wrapper.Data, &e) == nil && u.onOrder != nil {
			u.onOrder(&e)
		}
	case "outboundAccountPosition":
		var e struct {
			Balances []BalanceUpdate `json:"B"`
		}
		if json.Unmarshal(wrapper.Data, &e) == nil && u.onBalance != nil {
			u.onBalance(e.Balances)
		}
	}
}

func (u *UserDataWS) Close() {
	if u.client != nil {
		u.client.Close()
	}
	if u.cancel != nil {
		u.cancel()
	}
}