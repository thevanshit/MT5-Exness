package httpapi

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strconv"
	"time"

	"github.com/mt5-exness/backend/internal/algo"
	"github.com/mt5-exness/backend/internal/binance"
	"github.com/mt5-exness/backend/internal/db"
	"github.com/mt5-exness/backend/internal/oms"
	"github.com/mt5-exness/backend/internal/strategies"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/shopspring/decimal"
)

type Server struct {
	mux    *http.ServeMux
	oms    *oms.OMS
	engine *algo.Engine
	db     *db.DB
	client *binance.Client
}

func New(oms *oms.OMS, engine *algo.Engine, db *db.DB, client *binance.Client) *Server {
	s := &Server{
		mux:    http.NewServeMux(),
		oms:    oms,
		engine: engine,
		db:     db,
		client: client,
	}
	s.registerRoutes()
	return s
}

func (s *Server) registerRoutes() {
	s.mux.HandleFunc("/health", s.handleHealth)
	s.mux.HandleFunc("/balance", s.handleGetBalance)
	s.mux.HandleFunc("/positions", s.handleGetPositions)
	s.mux.HandleFunc("/orders", s.handleListOrders)
	s.mux.HandleFunc("/orders/place", s.handlePlaceOrder)
	s.mux.HandleFunc("/orders/cancel", s.handleCancelOrder)
	s.mux.HandleFunc("/strategies", s.handleListStrategies)
	s.mux.HandleFunc("/strategies/create", s.handleCreateStrategy)
	s.mux.HandleFunc("/strategies/", s.handleStrategyAction)
	s.mux.HandleFunc("/klines", s.handleGetKlines)
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Access-Control-Allow-Origin", "*")
	w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
	w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization")
	if r.Method == http.MethodOptions {
		w.WriteHeader(http.StatusNoContent)
		return
	}
	s.mux.ServeHTTP(w, r)
}

func (s *Server) handleHealth(w http.ResponseWriter, r *http.Request) {
	json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
}

func (s *Server) handleGetBalance(w http.ResponseWriter, r *http.Request) {
	if s.client == nil {
		http.Error(w, `{"error":"unauthorized"}`, 401)
		return
	}
	acct, err := s.client.GetAccount()
	if err != nil {
		http.Error(w, fmt.Sprintf(`{"error":"%s"}`, err.Error()), 500)
		return
	}
	json.NewEncoder(w).Encode(acct.Balances)
}

func (s *Server) handleGetPositions(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	var positions []map[string]interface{}
	if s.db != nil {
		rows, err := s.db.QueryxContext(ctx, "SELECT symbol, side, qty, entry_price FROM positions WHERE qty != 0")
		if err == nil {
			defer rows.Close()
			for rows.Next() {
				var sym, side string
				var qty, entry decimal.Decimal
				if rows.Scan(&sym, &side, &qty, &entry) == nil {
					positions = append(positions, map[string]interface{}{
						"symbol":     sym,
						"side":       side,
						"qty":        qty.String(),
						"entryPrice": entry.String(),
					})
				}
			}
		}
	}
	if positions == nil {
		positions = []map[string]interface{}{}
	}
	json.NewEncoder(w).Encode(positions)
}

func (s *Server) handleListOrders(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	var orders []map[string]interface{}
	if s.db != nil {
		rows, err := s.db.QueryxContext(ctx, "SELECT client_order_id, symbol, side, type, qty, price, status FROM orders ORDER BY created_at DESC LIMIT 100")
		if err == nil {
			defer rows.Close()
			for rows.Next() {
				var id, sym, side, ordType, status string
				var qty, price decimal.Decimal
				if rows.Scan(&id, &sym, &side, &ordType, &qty, &price, &status) == nil {
					orders = append(orders, map[string]interface{}{
						"clientOrderId": id,
						"symbol":        sym,
						"side":          side,
						"type":          ordType,
						"qty":           qty.String(),
						"price":         price.String(),
						"status":        status,
					})
				}
			}
		}
	}
	if orders == nil {
		orders = []map[string]interface{}{}
	}
	json.NewEncoder(w).Encode(orders)
}

func (s *Server) handlePlaceOrder(w http.ResponseWriter, r *http.Request) {
	if s.client == nil {
		http.Error(w, `{"error":"unauthorized"}`, 401)
		return
	}

	var req struct {
		Symbol    string  `json:"symbol"`
		Side      string  `json:"side"`
		Type      string  `json:"type"`
		Qty       float64 `json:"qty"`
		Price     float64 `json:"price"`
		StopPrice float64 `json:"stopPrice"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, `{"error":"invalid request"}`, 400)
		return
	}

	result := s.oms.SubmitOrder(r.Context(), &oms.OrderRequest{
		ID:        fmt.Sprintf("cli-%d", time.Now().UnixNano()),
		Symbol:    types.Symbol(req.Symbol),
		Side:      types.OrderSide(req.Side),
		Type:      types.OrderType(req.Type),
		Qty:       decimal.NewFromFloat(req.Qty),
		Price:     decimal.NewFromFloat(req.Price),
		StopPrice: decimal.NewFromFloat(req.StopPrice),
	})

	if result.Error != nil {
		http.Error(w, fmt.Sprintf(`{"error":"%s"}`, result.Error.Error()), 400)
		return
	}
	json.NewEncoder(w).Encode(result.Order)
}

func (s *Server) handleCancelOrder(w http.ResponseWriter, r *http.Request) {
	if s.client == nil {
		http.Error(w, `{"error":"unauthorized"}`, 401)
		return
	}

	var req struct {
		Symbol        string `json:"symbol"`
		ClientOrderID string `json:"clientOrderId"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, `{"error":"invalid request"}`, 400)
		return
	}

	if err := s.oms.CancelOrder(req.Symbol, req.ClientOrderID); err != nil {
		http.Error(w, fmt.Sprintf(`{"error":"%s"}`, err.Error()), 400)
		return
	}
	json.NewEncoder(w).Encode(map[string]string{"status": "canceled"})
}

func (s *Server) handleListStrategies(w http.ResponseWriter, r *http.Request) {
	strats := s.engine.ListStrategies()
	data := make([]map[string]interface{}, 0, len(strats))
	for _, s := range strats {
		data = append(data, map[string]interface{}{
			"id":     s.GetID(),
			"name":   s.GetName(),
			"symbol": s.GetSymbol(),
			"status": "running",
		})
	}
	json.NewEncoder(w).Encode(data)
}

func (s *Server) handleCreateStrategy(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Name   string             `json:"name"`
		Type   string             `json:"type"`
		Symbol string             `json:"symbol"`
		Params map[string]float64 `json:"params"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, `{"error":"invalid request"}`, 400)
		return
	}

	f := &strategies.Factory{}
	id := fmt.Sprintf("strat-%d", time.Now().UnixNano())
	strat := f.Create(req.Type, id, req.Name, req.Symbol, req.Params)

	s.engine.Register(strat)

	json.NewEncoder(w).Encode(map[string]interface{}{
		"id":     strat.GetID(),
		"name":   strat.GetName(),
		"symbol": strat.GetSymbol(),
		"status": "running",
	})
}

func (s *Server) handleStrategyAction(w http.ResponseWriter, r *http.Request) {
	id := r.URL.Path[len("/strategies/"):]

	var req struct {
		Action string `json:"action"`
	}
	if json.NewDecoder(r.Body).Decode(&req) != nil {
		http.Error(w, `{"error":"invalid request"}`, 400)
		return
	}

	var err error
	switch req.Action {
	case "start":
		err = s.engine.StartStrategy(id, r.Context(), nil)
	case "stop":
		err = s.engine.StopStrategy(id)
	case "pause":
		err = s.engine.PauseStrategy(id)
	case "resume":
		err = s.engine.ResumeStrategy(id)
	default:
		http.Error(w, `{"error":"unknown action"}`, 400)
		return
	}

	if err != nil {
		http.Error(w, fmt.Sprintf(`{"error":"%s"}`, err.Error()), 404)
		return
	}
	json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
}

func (s *Server) handleGetKlines(w http.ResponseWriter, r *http.Request) {
	symbol := r.URL.Query().Get("symbol")
	tf := r.URL.Query().Get("tf")
	limitStr := r.URL.Query().Get("limit")
	if tf == "" {
		tf = "1m"
	}
	limit := 100
	if limitStr != "" {
		if l, err := strconv.Atoi(limitStr); err == nil && l > 0 && l <= 1000 {
			limit = l
		}
	}

	klines, err := s.client.GetKlines(symbol, tf, limit)
	if err != nil {
		http.Error(w, fmt.Sprintf(`{"error":"%s"}`, err.Error()), 500)
		return
	}
	json.NewEncoder(w).Encode(klines)
}