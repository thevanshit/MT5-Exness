package oms

import (
	"context"
	"sync"
	"sync/atomic"
	"time"

	"github.com/mt5-exness/backend/internal/binance"
	"github.com/mt5-exness/backend/internal/db"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type OrderManager struct {
	client    *binance.Client
	db        *db.DB
	risk      *RiskManager
	orders    sync.Map
	orderSeq  atomic.Int64
	orderCh   chan *OrderRequest
	done      chan struct{}
	wg        sync.WaitGroup
	mu        sync.Mutex

	onOrderUpdate func(*types.WSOrderPayload)
	onFill        func(*types.Fill)
}

type OrderRequest struct {
	ID            string
	Symbol        types.Symbol
	Side          types.OrderSide
	Type          types.OrderType
	Qty           decimal.Decimal
	Price         decimal.Decimal
	StopPrice     decimal.Decimal
	TimeInForce   types.TimeInForce
	StrategyID    string
	TrailingDelta int

	ResultCh chan *OrderResult
}

type OrderResult struct {
	Order *types.Order
	Error error
}

func NewOrderManager(client *binance.Client, db *db.DB, risk *RiskManager) *OrderManager {
	return &OrderManager{
		client:  client,
		db:      db,
		risk:    risk,
		orderCh: make(chan *OrderRequest, 1000),
		done:    make(chan struct{}),
	}
}

func (om *OrderManager) Start() {
	om.wg.Add(1)
	go om.run()
	logger.Info().Msg("oms started")
}

func (om *OrderManager) run() {
	defer om.wg.Done()
	for {
		select {
		case <-om.done:
			for {
				select {
				case req := <-om.orderCh:
					om.executeOrder(req)
				default:
					return
				}
			}
		case req := <-om.orderCh:
			om.executeOrder(req)
		}
	}
}

func (om *OrderManager) executeOrder(req *OrderRequest) {
	if om.risk != nil {
		if err := om.risk.CheckOrder(req); err != nil {
			req.ResultCh <- &OrderResult{Error: err}
			return
		}
	}

	side := string(req.Side)
	orderType := string(req.Type)

	params := binance.NewOrderParams{
		Symbol:      req.Symbol.String(),
		Side:        side,
		Type:        orderType,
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

	resp, err := om.client.NewOrder(params)
	if err != nil {
		logger.Error().Err(err).Str("symbol", req.Symbol.String()).Msg("order failed")
		om.saveOrderError(req, err.Error())
		req.ResultCh <- &OrderResult{Error: err}
		return
	}

	order := om.respToOrder(resp, req)
	om.orders.Store(req.ID, order)

	go func() {
		if err := om.db.UpsertOrder(context.Background(), order); err != nil {
			logger.Error().Err(err).Msg("failed to persist order")
		}
	}()

	req.ResultCh <- &OrderResult{Order: order}
	logger.Info().
		Str("symbol", order.Symbol.String()).
		Str("side", order.Side.String()).
		Str("type", order.Type.String()).
		Msg("order placed")
}

func (om *OrderManager) respToOrder(r *binance.OrderResp, req *OrderRequest) *types.Order {
	price, _ := decimal.NewFromString(r.Price)
	sp, _ := decimal.NewFromString(r.StopPrice)
	qty, _ := decimal.NewFromString(r.Qty)
	eq, _ := decimal.NewFromString(r.Qty)
	ap, _ := decimal.NewFromString(r.AvgPrice)
	return &types.Order{
		ClientOrderID: r.ClientOrderID,
		ExchangeOrderID: string(rune(r.OrderID)),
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
		StrategyID:    req.StrategyID,
	}
}

func (om *OrderManager) saveOrderError(req *OrderRequest, errMsg string) {
	order := &types.Order{
		ClientOrderID: req.ID,
		Symbol:        req.Symbol,
		Side:          req.Side,
		Type:          req.Type,
		Status:        types.OrderStatusRejected,
		Qty:           req.Qty,
		StrategyID:    req.StrategyID,
	}
	om.orders.Store(req.ID, order)
	go func() {
		om.db.UpsertOrder(context.Background(), order)
	}()
}

func (om *OrderManager) SubmitOrder(ctx context.Context, req *OrderRequest) *OrderResult {
	if req.ID == "" {
		req.ID = binance.GenerateClientOrderID("ord")
	}
	req.ResultCh = make(chan *OrderResult, 1)

	select {
	case om.orderCh <- req:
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

func (om *OrderManager) PlaceMarket(symbol types.Symbol, side types.OrderSide, qty decimal.Decimal, strategyID string) *types.Order {
	req := &OrderRequest{
		ID:         binance.GenerateClientOrderID("mkt"),
		Symbol:     symbol,
		Side:       side,
		Type:       types.OrderTypeMarket,
		Qty:        qty,
		StrategyID: strategyID,
	}
	result := om.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (om *OrderManager) PlaceLimit(symbol types.Symbol, side types.OrderSide, qty, price decimal.Decimal, strategyID string) *types.Order {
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
	result := om.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (om *OrderManager) PlaceStopLoss(symbol types.Symbol, side types.OrderSide, qty, stopPrice decimal.Decimal, strategyID string) *types.Order {
	req := &OrderRequest{
		ID:         binance.GenerateClientOrderID("sl"),
		Symbol:     symbol,
		Side:       side,
		Type:       types.OrderTypeStop,
		Qty:        qty,
		StopPrice:  stopPrice,
		StrategyID: strategyID,
	}
	result := om.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (om *OrderManager) PlaceTrailingStop(symbol types.Symbol, side types.OrderSide, qty, triggerPrice decimal.Decimal, trailingBips int, strategyID string) *types.Order {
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
	result := om.SubmitOrder(context.Background(), req)
	if result.Error != nil {
		return nil
	}
	return result.Order
}

func (om *OrderManager) PlaceOCO(symbol types.Symbol, side types.OrderSide, qty decimal.Decimal, abovePrice, aboveStop, belowPrice, belowStop float64, strategyID string) ([]*types.Order, error) {
	clientID := binance.GenerateClientOrderID("oco")
	aboveType := "TAKE_PROFIT_LIMIT"
	belowType := "STOP_LOSS_LIMIT"

	params := &binance.OCOParams{
		Symbol:        symbol.String(),
		Side:          string(side),
		Quantity:      qty.String(),
		ClientOrderID: clientID,
		AboveType:    aboveType,
		AbovePrice:   formatF(abovePrice),
		AboveStopPrice: formatF(aboveStop),
		BelowType:    belowType,
		BelowPrice:   formatF(belowPrice),
		BelowStopPrice: formatF(belowStop),
		TimeInForce:   "GTC",
		RecvWindow:   5000,
	}

	resp, err := om.client.NewOCO(params)
	if err != nil {
		return nil, err
	}

	orders := make([]*types.Order, len(resp.Orders))
	for i, o := range resp.Orders {
		orders[i] = &types.Order{
			OrderID:       o.OrderID,
			ClientOrderID: o.ClientOrderID,
			Symbol:        symbol,
			Side:          side,
			Type:          types.OrderType(o.Type),
			Status:        types.OrderStatusNew,
			Qty:           qty,
		}
		om.orders.Store(o.ClientOrderID, orders[i])
	}

	return orders, nil
}

func (om *OrderManager) PlaceTWAP(symbol string, side string, quantity float64, duration int, limitPrice string) error {
	_, err := om.client.NewTWAP(symbol, side, quantity, duration, limitPrice)
	return err
}

func (om *OrderManager) CancelOrder(symbol, clientOrderID string) error {
	return om.client.CancelOrder(symbol, clientOrderID, 5000)
}

func (om *OrderManager) GetOrder(symbol, clientOrderID string) (*types.Order, error) {
	if o, ok := om.orders.Load(clientOrderID); ok {
		return o.(*types.Order), nil
	}
	resp, err := om.client.GetOrder(symbol, clientOrderID)
	if err != nil {
		return nil, err
	}
	qty, _ := decimal.NewFromString(resp.Qty)
	eq, _ := decimal.NewFromString(resp.Qty)
	ap, _ := decimal.NewFromString(resp.AvgPrice)
	sp, _ := decimal.NewFromString(resp.StopPrice)
	p, _ := decimal.NewFromString(resp.Price)
	return &types.Order{
		OrderID:       resp.OrderID,
		ClientOrderID: resp.ClientOrderID,
		Symbol:        types.Symbol(resp.Symbol),
		Side:          types.OrderSide(resp.Side),
		Type:          types.OrderType(resp.Type),
		Status:        types.OrderStatus(resp.Status),
		Qty:           qty,
		ExecutedQty:   eq,
		AvgPrice:      ap,
		StopPrice:     sp,
		Price:         p,
	}, nil
}

func (om *OrderManager) Reconcile(ctx context.Context) error {
	exchangeOrders, err := om.client.GetOpenOrders()
	if err != nil {
		return err
	}

	localOrders, err := om.db.GetOpenOrders(ctx)
	if err != nil {
		return err
	}

	localMap := make(map[string]bool)
	for _, o := range localOrders {
		localMap[o.ClientOrderID] = true
	}

	for _, eo := range exchangeOrders {
		if _, exists := localMap[eo.ClientOrderID]; !exists {
			logger.Warn().Str("orderId", eo.ClientOrderID).Msg("found missing local order from exchange")
			price, _ := decimal.NewFromString(eo.Price)
			qty, _ := decimal.NewFromString(eo.Qty)
			eq, _ := decimal.NewFromString(eo.Qty)
			order := &types.Order{
				ClientOrderID: eo.ClientOrderID,
				ExchangeOrderID: string(rune(eo.OrderID)),
				Symbol:        types.Symbol(eo.Symbol),
				Side:          types.OrderSide(eo.Side),
				Type:          types.OrderType(eo.Type),
				Status:        types.OrderStatus(eo.Status),
				Price:         price,
				Qty:           qty,
				ExecutedQty:   eq,
			}
			om.orders.Store(eo.ClientOrderID, order)
			om.db.UpsertOrder(ctx, order)
		}
	}

	return nil
}

func (om *OrderManager) Stop() {
	close(om.done)
	om.wg.Wait()
	logger.Info().Msg("oms stopped")
}

func formatF(f float64) string {
	return decimal.NewFromFloat(f).StringFixed(8)
}