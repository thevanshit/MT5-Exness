package binance

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/gorilla/websocket"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
)

type WsClient struct {
	conn           *websocket.Conn
	url            string
	mu             sync.Mutex
	done           chan struct{}
	closed         atomic.Bool
	onMsg          func([]byte)
	onClose        func()
	reconnectDelay time.Duration
	maxReconnects  int
	reconnects     int
}

func NewWsClient(url string) *WsClient {
	return &WsClient{
		url:            url,
		done:           make(chan struct{}),
		reconnectDelay: 3 * time.Second,
		maxReconnects:  10,
	}
}

func (c *WsClient) Connect(ctx context.Context, onMsg func([]byte), onClose func()) error {
	c.onMsg = onMsg
	c.onClose = onClose

	dialer := websocket.Dialer{ReadBufferSize: 4096, WriteBufferSize: 4096}
	conn, _, err := dialer.DialContext(ctx, c.url, nil)
	if err != nil {
		return fmt.Errorf("ws dial: %w", err)
	}
	c.conn = conn
	go c.readLoop(ctx)
	go c.pingLoop()
	return nil
}

func (c *WsClient) readLoop(ctx context.Context) {
	defer func() {
		if r := recover(); r != nil {
			logger.Error().Interface("panic", r).Msg("ws read loop panic")
		}
		c.mu.Lock()
		if c.conn != nil {
			c.conn.Close()
		}
		c.mu.Unlock()
		if c.onClose != nil {
			c.onClose()
		}
	}()

	for {
		select {
		case <-ctx.Done():
			return
		case <-c.done:
			return
		default:
			c.mu.Lock()
			conn := c.conn
			c.mu.Unlock()
			if conn == nil {
				return
			}
			_, reader, err := conn.NextReader()
			if err != nil {
				return
			}
			data, err := io.ReadAll(reader)
			if err != nil {
				continue
			}
			if c.onMsg != nil {
				c.onMsg(data)
			}
		}
	}
}

func (c *WsClient) pingLoop() {
	ticker := time.NewTicker(20 * time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-c.done:
			return
		case <-ticker.C:
			c.mu.Lock()
			conn := c.conn
			c.mu.Unlock()
			if conn != nil {
				conn.WriteMessage(websocket.PingMessage, nil)
			}
		}
	}
}

func (c *WsClient) Close() {
	c.closed.Store(true)
	close(c.done)
	c.mu.Lock()
	if c.conn != nil {
		c.conn.Close()
		c.conn = nil
	}
	c.mu.Unlock()
}

func (c *WsClient) reconnect(ctx context.Context) bool {
	if c.reconnects >= c.maxReconnects {
		return false
	}
	c.reconnects++
	time.Sleep(time.Duration(c.reconnects) * c.reconnectDelay)
	return c.reconnects < c.maxReconnects
}

type BinanceWS struct {
	client      *WsClient
	hub         interface{ BroadcastToSymbol(string, []byte) }
	symbols     []string
	timeframes  []string
	ctx         context.Context
	cancel      context.CancelFunc
	onTicker    func(*types.WSTickerPayload)
	onDepth     func(string, *types.DepthUpdatePayload)
	onKline     func(string, *types.WSCandlePayload)
	onTrade     func(*types.WSTradePayload)
	reconnecting atomic.Bool
}

func NewBinanceWS(hub interface{ BroadcastToSymbol(string, []byte) }) *BinanceWS {
	return &BinanceWS{hub: hub}
}

func (b *BinanceWS) SetOnTicker(f func(*types.WSTickerPayload)) { b.onTicker = f }
func (b *BinanceWS) SetOnDepth(f func(string, *types.DepthUpdatePayload)) { b.onDepth = f }
func (b *BinanceWS) SetOnKline(f func(string, *types.WSCandlePayload)) { b.onKline = f }
func (b *BinanceWS) SetOnTrade(f func(*types.WSTradePayload)) { b.onTrade = f }

func (b *BinanceWS) Connect(ctx context.Context, symbols []string, timeframes ...string) error {
	b.ctx, b.cancel = context.WithCancel(ctx)
	b.symbols = symbols
	b.timeframes = timeframes
	if len(b.timeframes) == 0 {
		b.timeframes = []string{"1m"}
	}

	streams := make([]string, 0, len(symbols)*(3+len(b.timeframes)))
	for _, s := range symbols {
		sl := strings.ToLower(s)
		for _, tf := range b.timeframes {
			streams = append(streams, sl+"@kline_"+tf)
		}
		streams = append(streams,
			sl+"@ticker@100ms",
			sl+"@depth20@100ms",
			sl+"@trade@100ms",
		)
	}
	url := "wss://stream.binance.com:9443/stream?streams=" + strings.Join(streams, "/")

	b.client = NewWsClient(url)
	return b.client.Connect(ctx, b.handleMessage, b.handleClose)
}

func (b *BinanceWS) reconnectLoop() {
	connectCtx, connectCancel := context.WithCancel(context.Background())
	defer connectCancel()

	for attempt := 1; ; attempt++ {
		select {
		case <-b.ctx.Done():
			return
		case <-time.After(time.Duration(attempt) * 3 * time.Second):
			if attempt > 10 {
				logger.Error().Msg("ws max reconnects reached")
				return
			}
			logger.Warn().Int("attempt", attempt).Msg("ws reconnecting to binance")
			if err := b.Connect(connectCtx, b.symbols); err != nil {
				logger.Error().Err(err).Msg("ws reconnect failed")
				continue
			}
			logger.Info().Msg("ws reconnected")
			return
		}
	}
}

func (b *BinanceWS) handleClose() {
	if !b.reconnecting.CompareAndSwap(false, true) {
		return
	}
	logger.Warn().Msg("ws connection closed, reconnecting")
	b.cancel()
	go b.reconnectLoop()
}

func (b *BinanceWS) handleMessage(data []byte) {
	var wrapper struct {
		Stream string          `json:"stream"`
		Data   json.RawMessage `json:"data"`
	}
	if json.Unmarshal(data, &wrapper) != nil {
		return
	}

	sym := extractSymbol(wrapper.Stream)
	eventType := extractEventType(wrapper.Stream)

	switch eventType {
	case "ticker":
		b.handleTicker(sym, wrapper.Data)
	case "depth20":
		b.handleDepth(sym, wrapper.Data)
	case "kline":
		b.handleKline(sym, wrapper.Data, extractTF(wrapper.Stream))
	case "trade":
		b.handleTrade(sym, wrapper.Data)
	}
}

func (b *BinanceWS) handleTicker(sym string, data json.RawMessage) {
	var t types.WsTickerPayload
	if json.Unmarshal(data, &t) != nil {
		return
	}
	payload := t.ToPayload()

	if b.onTicker != nil {
		b.onTicker(payload)
	}

	msg := types.WSMessage{
		Type:   types.WSTypeTicker,
		Symbol: types.Symbol(sym),
		Data:   payload,
		Time:   time.Now().UnixMilli(),
	}
	b.broadcast(msg)
}

func (b *BinanceWS) handleDepth(sym string, data json.RawMessage) {
	var du types.DepthUpdatePayload
	if json.Unmarshal(data, &du) != nil {
		return
	}

	if b.onDepth != nil {
		b.onDepth(sym, &du)
	}

	bids := make([][]float64, len(du.Bids))
	for i, level := range du.Bids {
		bids[i] = []float64{types.StrToFloat(level[0]), types.StrToFloat(level[1])}
	}
	asks := make([][]float64, len(du.Asks))
	for i, level := range du.Asks {
		asks[i] = []float64{types.StrToFloat(level[0]), types.StrToFloat(level[1])}
	}
	payload := &types.WSOrderbookPayload{
		Symbol:     sym,
		Bids:       bids,
		Asks:       asks,
		LastUpdate: du.FinalUpdateID,
		ServerTime: du.EventTime,
	}

	msg := types.WSMessage{
		Type:   types.WSTypeOrderbook,
		Symbol: types.Symbol(sym),
		Data:   payload,
		Time:   time.Now().UnixMilli(),
	}
	b.broadcast(msg)
}

func (b *BinanceWS) handleKline(sym string, data json.RawMessage, tf string) {
	var k struct {
		K struct {
			T  int64  `json:"t"`
			O  string `json:"o"`
			H  string `json:"h"`
			L  string `json:"l"`
			C  string `json:"c"`
			V  string `json:"v"`
			T2 int64  `json:"T"`
			X  bool   `json:"x"`
		} `json:"k"`
	}
	if json.Unmarshal(data, &k) != nil {
		return
	}

	payload := &types.WSCandlePayload{
		Symbol:    sym,
		TF:        tf,
		Time:      k.K.T,
		Open:      types.StrToFloat(k.K.O),
		High:      types.StrToFloat(k.K.H),
		Low:       types.StrToFloat(k.K.L),
		Close:     types.StrToFloat(k.K.C),
		Volume:    types.StrToFloat(k.K.V),
		CloseTime: k.K.T2,
		IsClosed:  k.K.X,
	}

	if b.onKline != nil {
		b.onKline(sym, payload)
	}

	msg := types.WSMessage{
		Type:   types.WSTypeCandle,
		Symbol: types.Symbol(sym),
		Data:   payload,
		Time:   time.Now().UnixMilli(),
	}
	b.broadcast(msg)
}

func (b *BinanceWS) handleTrade(sym string, data json.RawMessage) {
	var t struct {
		Symbol string `json:"s"`
		ID     int64  `json:"t"`
		Price  string `json:"p"`
		Qty    string `json:"q"`
		Time   int64  `json:"T"`
		M      bool   `json:"m"`
	}
	if json.Unmarshal(data, &t) != nil {
		return
	}

	payload := &types.WSTradePayload{
		Symbol:       sym,
		ID:           t.ID,
		Price:        types.StrToFloat(t.Price),
		Qty:          types.StrToFloat(t.Qty),
		Time:         t.Time,
		IsBuyerMaker: t.M,
	}

	if b.onTrade != nil {
		b.onTrade(payload)
	}

	msg := types.WSMessage{
		Type:   types.WSTypeTrade,
		Symbol: types.Symbol(sym),
		Data:   payload,
		Time:   time.Now().UnixMilli(),
	}
	b.broadcast(msg)
}

func (b *BinanceWS) broadcast(msg types.WSMessage) {
	if b.hub == nil {
		return
	}
	data, _ := json.Marshal(msg)
	if msg.Symbol != "" {
		b.hub.BroadcastToSymbol(msg.Symbol.String(), data)
	}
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
		et := parts[1]
		if et == "kline" || strings.HasPrefix(et, "kline_") {
			return "kline"
		}
		return et
	}
	return ""
}

func extractTF(stream string) string {
	parts := strings.Split(stream, "@")
	for _, p := range parts {
		if strings.HasPrefix(p, "kline_") {
			return strings.TrimPrefix(p, "kline_")
		}
	}
	return "1m"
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
	client     *WsClient
	listenKey  string
	ctx        context.Context
	cancel     context.CancelFunc
	onOrder    func(*types.WSOrderPayload)
	onBalance  func(string, string, string)
	keepAlive  *time.Ticker
}

func NewUserDataWS() *UserDataWS {
	return &UserDataWS{}
}

func (u *UserDataWS) SetOnOrder(f func(*types.WSOrderPayload)) { u.onOrder = f }
func (u *UserDataWS) SetOnBalance(f func(string, string, string)) { u.onBalance = f }

func (u *UserDataWS) Connect(ctx context.Context, listenKey string) error {
	u.ctx, u.cancel = context.WithCancel(ctx)
	u.listenKey = listenKey
	url := "wss://stream.binance.com:9443/stream?listenKey=" + listenKey
	u.client = NewWsClient(url)
	u.keepAlive = time.NewTicker(30 * time.Minute)
	go func() {
		for {
			select {
			case <-u.ctx.Done():
				return
			case <-u.keepAlive.C:
				// Keep alive is handled by signed request from main
			}
		}
	}()
	return u.client.Connect(ctx, u.handleMessage, nil)
}

func (u *UserDataWS) handleMessage(data []byte) {
	var wrapper struct {
		Stream string          `json:"stream"`
		Data   json.RawMessage `json:"data"`
	}
	if json.Unmarshal(data, &wrapper) != nil {
		return
	}

	var event struct {
		Event string `json:"e"`
	}
	if json.Unmarshal(wrapper.Data, &event) != nil {
		return
	}

	if event.Event == "executionReport" {
		var e struct {
			Symbol    string `json:"s"`
			OrderID   int64  `json:"i"`
			ClientID  string `json:"c"`
			Side      string `json:"S"`
			Type      string `json:"o"`
			Status    string `json:"X"`
			Qty       string `json:"q"`
			Price     string `json:"p"`
			StopPrc   string `json:"P"`
			ExecQty   string `json:"l"`
			AvgPrice  string `json:"L"`
			Time      int64  `json:"T"`
			UpdateTime int64 `json:"u"`
		}
		if json.Unmarshal(wrapper.Data, &e) == nil && u.onOrder != nil {
			u.onOrder(&types.WSOrderPayload{
				OrderID:       e.OrderID,
				ClientOrderID: e.ClientID,
				Symbol:        e.Symbol,
				Side:          e.Side,
				Type:          e.Type,
				Status:        e.Status,
				Qty:           types.StrToFloat(e.Qty),
				Price:         types.StrToFloat(e.Price),
				StopPrice:     types.StrToFloat(e.StopPrc),
				ExecutedQty:   types.StrToFloat(e.ExecQty),
				AvgPrice:      types.StrToFloat(e.AvgPrice),
				CreateTime:    e.Time,
				UpdateTime:    e.UpdateTime,
			})
		}
	} else if event.Event == "outboundAccountPosition" || event.Event == "balanceUpdate" {
		var e struct {
			Balances []struct {
				Asset  string `json:"a"`
				Free   string `json:"f"`
				Locked string `json:"l"`
			} `json:"B"`
		}
		if json.Unmarshal(wrapper.Data, &e) == nil && u.onBalance != nil {
			for _, b := range e.Balances {
				u.onBalance(b.Asset, b.Free, b.Locked)
			}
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

func init() {
	_ = strconv.Itoa(0)
	_ = time.Second
}