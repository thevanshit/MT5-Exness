package main

import (
	"context"
	"fmt"
	"net/http"
	"os"
	"os/signal"
	"sync"
	"syscall"
	"time"

	"github.com/mt5-exness/backend/internal/algo"
	"github.com/mt5-exness/backend/internal/binance"
	"github.com/mt5-exness/backend/internal/config"
	"github.com/mt5-exness/backend/internal/db"
	"github.com/mt5-exness/backend/internal/logger"
	"github.com/mt5-exness/backend/internal/market"
	"github.com/mt5-exness/backend/internal/orderbook"
	"github.com/mt5-exness/backend/internal/oms"
	"github.com/mt5-exness/backend/internal/types"
	"github.com/mt5-exness/backend/internal/websocket"
	"github.com/shopspring/decimal"
)

type App struct {
	config     *config.Config
	db         *db.DB
	wsServer   *websocket.Server
	wsClient   *binance.BinanceWS
	userDataWS *binance.UserDataWS
	oms        *oms.OrderManager
	risk       *oms.RiskManager
	engine     *algo.Engine
	marketMgr  *market.MultiMarketManager
	cancelFn   context.CancelFunc
}

func main() {
	logger.Init("info", false)
	logger.Info().Msg("starting Exness Trading Terminal")

	cfg, err := config.Load("config.yaml")
	if err != nil {
		logger.Warn().Err(err).Msg("config not found, using defaults")
		cfg = &config.Config{
			Server:  config.ServerConfig{Host: "0.0.0.0", Port: 8080},
			Binance: config.BinanceConfig{Testnet: true},
			Market:  config.MarketConfig{Symbols: []string{"BTCUSDT", "ETHUSDT"}, OrderbookDepth: 100, Timeframes: []string{"1m", "5m", "1h", "1d"}},
			Algo:    config.AlgoConfig{MaxStrategies: 10},
			Logging: config.LoggingConfig{Level: "info", Format: "text"},
		}
	}

	app := &App{config: cfg}

	if err := app.init(context.Background()); err != nil {
		logger.Fatal().Err(err).Msg("app init failed")
	}

	app.start(context.Background())
	app.waitShutdown()
}

func (a *App) init(ctx context.Context) error {
	ctx, cancel := context.WithCancel(ctx)
	a.cancelFn = cancel

	dbConn := os.Getenv("DATABASE_URL")
	if dbConn == "" {
		dbConn = "postgres://postgres:postgres@localhost:5432/trading?sslmode=disable"
	}

	database, err := db.Connect(dbConn)
	if err != nil {
		logger.Warn().Err(err).Msg("db connection failed, running without persistence")
		database = nil
	} else {
		if err := database.RunMigrations(""); err != nil {
			logger.Warn().Err(err).Msg("migrations failed")
		}
		a.db = database
	}

	a.marketMgr = market.NewMultiMarketManager()
	for _, sym := range a.config.Market.Symbols {
		a.marketMgr.Register(types.Symbol(sym), a.config.Market.OrderbookDepth)
	}

	apiKey := os.Getenv("BINANCE_API_KEY")
	secretKey := os.Getenv("BINANCE_SECRET_KEY")
	var client *binance.Client
	if apiKey != "" && secretKey != "" {
		client = binance.NewClient(apiKey, secretKey, a.config.Binance.Testnet)
		logger.Info().Msg("binance client authenticated")
	} else {
		client = binance.NewClient("", "", a.config.Binance.Testnet)
		logger.Warn().Msg("binance client in read-only mode (no API keys)")
	}

	a.risk = oms.NewRiskManager(
		decimal.NewFromFloat(1000),
		decimal.NewFromFloat(10000),
		5,
		decimal.NewFromFloat(0.1),
		decimal.NewFromFloat(500),
	)

	a.oms = oms.NewOrderManager(client, a.db, a.risk)
	a.oms.Start()

	wsAddr := fmt.Sprintf("%s:%d", a.config.Server.Host, a.config.Server.Port)
	a.wsServer = websocket.NewServer(wsAddr)

	hub := websocket.NewHub()
	a.wsServer = &websocket.Server{
		Hub_: hub,
		Addr: wsAddr,
	}

	wsHub := hub
	bnWS := binance.NewBinanceWS(wsHub)
	bnWS.SetOnTicker(func(payload *types.WSTickerPayload) {
		a.marketMgr.UpdateTicker(payload)
	})

	bnWS.SetOnDepth(func(symbol string, du *types.DepthUpdatePayload) {
		if md := a.marketMgr.Get(types.Symbol(symbol)); md != nil {
			update := &orderbook.DepthUpdate{
				FirstUpdateID:    du.FirstUpdateID,
				PreFinalUpdateID: du.PreFinalUpdateID,
				FinalUpdateID:    du.FinalUpdateID,
				Bids:             du.Bids,
				Asks:             du.Asks,
			}
			md.Orderbook().ApplyUpdate(update)
		}
	})

	if err := bnWS.Connect(ctx, a.config.Market.Symbols); err != nil {
		logger.Error().Err(err).Msg("binance ws connection failed")
	}

	a.wsClient = bnWS

	if client != nil && apiKey != "" {
		acct, err := client.GetAccount()
		if err == nil {
			for _, bal := range acct.Balances {
				free, _ := decimal.NewFromString(bal.Free)
				locked, _ := decimal.NewFromString(bal.Locked)
				if a.db != nil {
					a.db.UpsertBalance(ctx, bal.Asset, free, locked)
				}
			}
			logger.Info().Msg("account synced")
		}
	}

	a.engine = algo.NewEngine()

	return nil
}

func (a *App) start(ctx context.Context) {
	a.wsServer.Start()
	logger.Info().Msg("all services started")
}

func (a *App) waitShutdown() {
	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit
	logger.Info().Msg("shutting down...")

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	if a.cancelFn != nil {
		a.cancelFn()
	}
	if a.wsClient != nil {
		a.wsClient.Close()
	}
	if a.oms != nil {
		a.oms.Stop()
	}
	if a.engine != nil {
		a.engine.Stop()
	}
	if a.db != nil {
		a.db.Close()
	}
	logger.Info().Msg("shutdown complete")
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}

type Symbol string