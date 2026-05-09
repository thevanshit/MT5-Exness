package config

import (
	"os"

	"gopkg.in/yaml.v3"
)

type Config struct {
	Server   ServerConfig   `yaml:"server"`
	Binance  BinanceConfig  `yaml:"binance"`
	Market   MarketConfig   `yaml:"market"`
	Algo     AlgoConfig     `yaml:"algo"`
	Logging  LoggingConfig  `yaml:"logging"`
}

type ServerConfig struct {
	Host         string `yaml:"host"`
	Port         int    `yaml:"port"`
	ReadTimeout  string `yaml:"read_timeout"`
	WriteTimeout string `yaml:"write_timeout"`
}

type BinanceConfig struct {
	Testnet bool        `yaml:"testnet"`
	WS      WSConfig    `yaml:"ws"`
	REST    RESTConfig  `yaml:"rest"`
}

type WSConfig struct {
	PingInterval   string `yaml:"ping_interval"`
	PongTimeout    string `yaml:"pong_timeout"`
	ReconnectDelay string `yaml:"reconnect_delay"`
	MaxReconnects  int    `yaml:"max_reconnects"`
}

type RESTConfig struct {
	Timeout    string `yaml:"timeout"`
	MaxRetries int    `yaml:"max_retries"`
}

type MarketConfig struct {
	Symbols        []string `yaml:"symbols"`
	OrderbookDepth int      `yaml:"orderbook_depth"`
	Timeframes     []string `yaml:"timeframes"`
}

type AlgoConfig struct {
	MaxStrategies int `yaml:"max_strategies"`
}

type LoggingConfig struct {
	Level  string `yaml:"level"`
	Format string `yaml:"format"`
}

func Load(path string) (*Config, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}

	var cfg Config
	if err := yaml.Unmarshal(data, &cfg); err != nil {
		return nil, err
	}

	return &cfg, nil
}