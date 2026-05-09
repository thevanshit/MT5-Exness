package oms

import (
	"context"
	"fmt"
	"sync"
	"sync/atomic"
	"time"

	"github.com/mt5-exness/backend/internal/binance"
	"github.com/mt5-exness/backend/internal/db"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type OMS struct {
	client    *binance.Client
	db        *db.DB
	risk      *RiskManager
	orders    sync.Map
	orderSeq  atomic.Int64
	orderCh   chan *OrderRequest
	done      chan struct{}
	wg        sync.WaitGroup

	onOrderUpdate func(*types.WSOrderPayload)
	onFill        func(*types.Fill)
}

type OrderRequest struct {
	ID             string
	Symbol         types.Symbol
	Side           types.OrderSide
	Type           types.OrderType
	Qty            decimal.Decimal
	Price          decimal.Decimal
	StopPrice      decimal.Decimal
	TimeInForce    types.TimeInForce
	StrategyID     string
	TrailingDelta  int
	ResultCh       chan *OrderResult
}

type OrderResult struct {
	Order *types.Order
	Error error
}

func NewOMS(client *binance.Client, database *db.DB, risk *RiskManager) *OMS {
	return &OMS{
		client:  client,
		db:      database,
		risk:    risk,
		orderCh: make(chan *OrderRequest, 1000),
		done:    make(chan struct{}),
	}
}

func (o *OMS) SetOnOrderUpdate(f func(*types.WSOrderPayload)) { o.onOrderUpdate = f }

func (o *OMS) Start() {
	o.wg.Add(1)
	go o.run()
	logger.Info().Msg("oms started")
}

func (o *OMS) run() {
	defer o.wg.Done()
	for {
		select {
		case <-o.done:
			for {
				select {
				case req := <-o.orderCh:
					o.executeOrder(req)
				default:
					return
				}
			}
		case req := <-o.orderCh:
			o.executeOrder(req)
		}
	}
}

func (o *OMS) executeOrder(req *OrderRequest) {
	if o.risk != nil {
		if err := o.risk.CheckOrder(req); err != nil {
			req.ResultCh <- &OrderResult{Error: err}
			return
		}
	}

	params := binance.NewOrderParams{
		Symbol:      req.Symbol.String(),
		Side:        string(req.Side),
		Type:        string(req.Type),
		Quantity:    req.Qty.String(),
		Price:       req.Price.String(),
		StopPrice:   req.StopPrice.String(),
		TimeInForce: string(req.TimeInForce),
		NewClientID: req.ID,
		RecvWindow:  5000,
	}
	if req.TrailingDelta > 0 {
		params.TrailingDelta = req.TrailingDelta
	}

	resp, err := o.client.NewOrder(params)
	if err != nil {
		logger.Error().Err(err).Str("symbol", req.Symbol.String()).Msg("order failed")
		o.saveOrderError(req, err.Error())
		req.ResultCh <- &OrderResult{Error: err}
		return
	}

	order := o.respToOrder(resp, req)
	o.orders.Store(req.ID, order)

	go func() {
		if o.db != nil {
			if err := o.db.UpsertOrder(context.Background(), order); err != nil {
				logger.Error().Err(err).Msg("failed to persist order")
			}
		}
	}()

	req.ResultCh <- &OrderResult{Order: order}
	logger.Info().
		Str("symbol", order.Symbol.String()).
		Str("side", string(order.Side)).
		Str("type", string(order.Type)).
		Msg("order placed")
}

func (o *OMS) respToOrder(r *binance.OrderResp, req *OrderRequest) *types.Order {
	price, _ := decimal.NewFromString(r.Price)
	sp, _ := decimal.NewFromString(r.StopPrice)
	qty, _ := decimal.NewFromString(r.OrigQty)
	eq, _ := decimal.NewFromString(r.ExecutedQty)
	ap, _ := decimal.NewFromString(r.AvgPrice)
	return &types.Order{
		ClientOrderID:   r.ClientOrderID,
		ExchangeOrderID: fmt.Sprintf("%d", r.OrderID),
		Symbol:        req.Symbol,
		Side:          req.Side,
		Type:          req.Type,
		Status:        types.OrderStatus(r.Status),
		Price:         price,
		StopPrice:     sp,
		Qty:           qty,
		ExecutedQty:   eq,
		AvgPrice:      ap,
		TimeInForce:   req.TimeInForce,
		StrategyID:   req.StrategyID,
	}
}

func (o *OMS) saveOrderError(req *OrderRequest, errMsg string) {
	order := &types.Order{
		ClientOrderID: req.ID,
		Symbol:        req.Symbol,
		Side:          req.Side,
		Type:          req.Type,
		Status:        types.OrderStatusRejected,
		Qty:           req.Qty,
		StrategyID:    req.StrategyID,
	}
	o.orders.Store(req.ID, order)
	go func() {
		if o.db != nil {
			o.db.UpsertOrder(context.Background(), order)
		}
	}()
}

func (o *OMS) SubmitOrder(ctx context.Context, req *OrderRequest) *OrderResult {
	if req.ID == "" {
		req.ID = binance.GenerateClientOrderID("ord")
	}
	req.ResultCh = make(chan *OrderResult, 1)

	select {
	case o.orderCh <- req:
		select {
		case result := <-req.ResultCh:
			return result
		case <-ctx.Done():
			return &OrderResult{Error: ctx.Err()}
		case <-time.After(30 * time.Second):
			return &OrderResult{Error: fmt.Errorf("order timeout")}
		}
	case <-ctx.Done():
		return &OrderResult{Error: ctx.Err()}
	}
}

func (o *OMS) PlaceMarket(symbol types.Symbol, side types.OrderSide, qty decimal.Decimal, strategyID string) *types.Order {
	req := &OrderRequest{
		ID:         binance.GenerateClientOrderID("mkt"),
		Symbol:     symbol,
		Side:       side,
		Type:       types.OrderTypeMarket,
		Qty:        qty,
		StrategyID: strategyID,
	}
	result := o.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (o *OMS) PlaceLimit(symbol types.Symbol, side types.OrderSide, qty, price decimal.Decimal, strategyID string) *types.Order {
	req := &OrderRequest{
		ID:         binance.GenerateClientOrderID("lmt"),
		Symbol:     symbol,
		Side:       side,
		Type:       types.OrderTypeLimit,
		Qty:        qty,
		Price:      price,
		TimeInForce: types.TimeInForceGTC,
		StrategyID: strategyID,
	}
	result := o.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (o *OMS) PlaceStopLoss(symbol types.Symbol, side types.OrderSide, qty, stopPrice decimal.Decimal, strategyID string) *types.Order {
	req := &OrderRequest{
		ID:         binance.GenerateClientOrderID("sl"),
		Symbol:     symbol,
		Side:       side,
		Type:       types.OrderTypeStop,
		Qty:        qty,
		StopPrice:  stopPrice,
		StrategyID: strategyID,
	}
	result := o.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (o *OMS) PlaceTrailingStop(symbol types.Symbol, side types.OrderSide, qty, triggerPrice decimal.Decimal, trailingBips int, strategyID string) *types.Order {
	req := &OrderRequest{
		ID:            binance.GenerateClientOrderID("ts"),
		Symbol:        symbol,
		Side:          side,
		Type:          types.OrderTypeStopLimit,
		Qty:           qty,
		StopPrice:     triggerPrice,
		TrailingDelta: trailingBips,
		StrategyID:    strategyID,
	}
	result := o.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (o *OMS) PlaceOCO(symbol types.Symbol, side types.OrderSide, qty decimal.Decimal, abovePrice, aboveStop, belowPrice, belowStop float64, strategyID string) ([]*types.Order, error) {
	clientID := binance.GenerateClientOrderID("oco")

	params := &binance.OCOParams{
		Symbol:        symbol.String(),
		Side:          string(side),
		Quantity:      qty.String(),
		ClientOrderID: clientID,
		AboveType:     "TAKE_PROFIT_LIMIT",
		AbovePrice:    decimal.NewFromFloat(abovePrice).String(),
		AboveStopPrice: decimal.NewFromFloat(aboveStop).String(),
		BelowType:     "STOP_LOSS_LIMIT",
		BelowPrice:    decimal.NewFromFloat(belowPrice).String(),
		BelowStopPrice: decimal.NewFromFloat(belowStop).String(),
		TimeInForce:   "GTC",
		RecvWindow:    5000,
	}

	resp, err := o.client.NewOCO(params)
	if err != nil {
		return nil, err
	}

	orders := make([]*types.Order, len(resp.Orders))
	for i, ox := range resp.Orders {
		orders[i] = &types.Order{
			OrderID:       ox.OrderID,
			ClientOrderID: ox.ClientOrderID,
			Symbol:        symbol,
			Side:          side,
			Type:          types.OrderType(ox.Type),
			Status:        types.OrderStatusNew,
			Qty:           qty,
		}
		o.orders.Store(ox.ClientOrderID, orders[i])
	}

	return orders, nil
}

func (o *OMS) PlaceTWAP(symbol, side string, quantity float64, duration int, limitPrice string) error {
	_, err := o.client.NewTWAP(symbol, side, quantity, duration, limitPrice)
	return err
}

func (o *OMS) CancelOrder(symbol, clientOrderID string) error {
	return o.client.CancelOrder(symbol, clientOrderID, 5000)
}

func (o *OMS) GetOrder(symbol, clientOrderID string) (*types.Order, error) {
	if ord, ok := o.orders.Load(clientOrderID); ok {
		return ord.(*types.Order), nil
	}
	resp, err := o.client.GetOrder(symbol, clientOrderID)
	if err != nil {
		return nil, err
	}
	qty, _ := decimal.NewFromString(resp.OrigQty)
	eq, _ := decimal.NewFromString(resp.ExecutedQty)
	ap, _ := decimal.NewFromString(resp.AvgPrice)
	sp, _ := decimal.NewFromString(resp.StopPrice)
	p, _ := decimal.NewFromString(resp.Price)
	return &types.Order{
		OrderID:        resp.OrderID,
		ClientOrderID:  resp.ClientOrderID,
		Symbol:         types.Symbol(resp.Symbol),
		Side:           types.OrderSide(resp.Side),
		Type:           types.OrderType(resp.Type),
		Status:         types.OrderStatus(resp.Status),
		Qty:            qty,
		ExecutedQty:    eq,
		AvgPrice:       ap,
		StopPrice:      sp,
		Price:          p,
	}, nil
}

func (o *OMS) Reconcile(ctx context.Context) error {
	if o.db == nil {
		return nil
	}
	exchangeOrders, err := o.client.GetOpenOrders()
	if err != nil {
		return err
	}

	localOrders, err := o.db.GetOpenOrders(ctx)
	if err != nil {
		return err
	}

	localMap := make(map[string]bool)
	for _, ord := range localOrders {
		localMap[ord.ClientOrderID] = true
	}

	for _, eo := range exchangeOrders {
		if _, exists := localMap[eo.ClientOrderID]; !exists {
			logger.Warn().Str("orderId", eo.ClientOrderID).Msg("found missing local order from exchange")
			price, _ := decimal.NewFromString(eo.Price)
			qty, _ := decimal.NewFromString(eo.OrigQty)
			eq, _ := decimal.NewFromString(eo.ExecutedQty)
			order := &types.Order{
				ClientOrderID:   eo.ClientOrderID,
				ExchangeOrderID:  fmt.Sprintf("%d", eo.OrderID),
				Symbol:         types.Symbol(eo.Symbol),
				Side:           types.OrderSide(eo.Side),
				Type:           types.OrderType(eo.Type),
				Status:         types.OrderStatus(eo.Status),
				Price:          price,
				Qty:            qty,
				ExecutedQty:    eq,
			}
			o.orders.Store(eo.ClientOrderID, order)
			o.db.UpsertOrder(ctx, order)
		}
	}

	return nil
}

func (o *OMS) OnOrderUpdate(p *types.WSOrderPayload) {
	order := &types.Order{
		ClientOrderID:   p.ClientOrderID,
		ExchangeOrderID: fmt.Sprintf("%d", p.OrderID),
		Symbol:          types.Symbol(p.Symbol),
		Side:            types.OrderSide(p.Side),
		Type:            types.OrderType(p.Type),
		Status:          types.OrderStatus(p.Status),
		Price:           decimal.NewFromFloat(p.Price),
		StopPrice:       decimal.NewFromFloat(p.StopPrice),
		Qty:             decimal.NewFromFloat(p.Qty),
		ExecutedQty:     decimal.NewFromFloat(p.ExecutedQty),
		AvgPrice:        decimal.NewFromFloat(p.AvgPrice),
		CreateTime:      p.CreateTime,
		UpdateTime:      p.UpdateTime,
	}
	o.orders.Store(p.ClientOrderID, order)
	go func() {
		if o.db != nil {
			o.db.UpsertOrder(context.Background(), order)
		}
	}()
}

func (o *OMS) Stop() {
	close(o.done)
	o.wg.Wait()
	logger.Info().Msg("oms stopped")
}

func (o *OMS) HandleOrderUpdate(payload *types.WSOrderPayload) {
	if o.onOrderUpdate != nil {
		o.onOrderUpdate(payload)
	}
}

func (o *OMS) SyncFromExchange(ctx context.Context) {
	if o.client == nil {
		return
	}
	openOrders, err := o.client.GetOpenOrders()
	if err != nil {
		logger.Error().Err(err).Msg("failed to get open orders for sync")
		return
	}
	for _, oo := range openOrders {
		qty, _ := decimal.NewFromString(oo.OrigQty)
		eq, _ := decimal.NewFromString(oo.ExecutedQty)
		price, _ := decimal.NewFromString(oo.Price)
		order := &types.Order{
			ClientOrderID:   oo.ClientOrderID,
			ExchangeOrderID:  fmt.Sprintf("%d", oo.OrderID),
			Symbol:          types.Symbol(oo.Symbol),
			Side:            types.OrderSide(oo.Side),
			Type:            types.OrderType(oo.Type),
			Status:          types.OrderStatus(oo.Status),
			Qty:             qty,
			ExecutedQty:     eq,
			AvgPrice:        price,
		}
		o.orders.Store(oo.ClientOrderID, order)
	}
	logger.Info().Int("count", len(openOrders)).Msg("synced open orders from exchange")
}
