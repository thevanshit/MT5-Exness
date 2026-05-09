.PHONY: all build dev run clean test lint frontend frontend-deps docker-up docker-down

export PATH := /opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin

GO := go
NPM := npm
BINARY_NAME := mt5-exness
VERSION := $(shell git describe --always --tags 2>/dev/null || echo "dev")
BUILD_TIME := $(shell date -u '+%Y-%m-%d_%H:%M:%S')

FRONTEND_DIR := frontend
BACKEND_DIR := backend
DIST_DIR := $(FRONTEND_DIR)/dist
BINARY := $(BACKEND_DIR)/$(BINARY_NAME)

all: build

frontend-deps:
	cd $(FRONTEND_DIR) && $(NPM) install

frontend-build: frontend-deps
	cd $(FRONTEND_DIR) && $(NPM) run build

backend-build:
	cd $(BACKEND_DIR) && $(GO) build -ldflags="-s -w -X main.version=$(VERSION) -X main.buildTime=$(BUILD_TIME)" -o $(BINARY_NAME) ./cmd/serve

build: frontend-build backend-build

run: build
	./$(BINARY)

dev:
	cd $(FRONTEND_DIR) && ./node_modules/.bin/vite &
	sleep 3
	cd $(BACKEND_DIR) && $(GO) run cmd/serve/main.go

backend-dev:
	cd $(BACKEND_DIR) && $(GO) run cmd/serve/main.go

dev-backend-only:
	cd $(BACKEND_DIR) && $(GO) run cmd/serve/main.go

clean:
	rm -f $(BINARY)
	rm -rf $(DIST_DIR)

test:
	cd $(BACKEND_DIR) && $(GO) test ./... -v -count=1

lint:
	cd $(BACKEND_DIR) && $(GO) vet ./...
	cd $(BACKEND_DIR) && $(GO) fmt ./...

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

help:
	@echo "MT5-Exness Trading Terminal - Build System"
	@echo ""
	@echo "Available targets:"
	@echo "  all              Build everything (frontend + backend)"
	@echo "  build            Same as all"
	@echo "  frontend-deps    Install npm dependencies"
	@echo "  frontend-build   Build frontend only"
	@echo "  backend-build    Build backend binary only"
	@echo "  run              Build and run the terminal"
	@echo "  dev              Run frontend dev server + backend"
	@echo "  dev-backend-only Run backend only (use with frontend already running)"
	@echo "  clean            Remove build artifacts"
	@echo "  test             Run backend tests"
	@echo "  lint             Run go vet and fmt"
	@echo "  docker-up        Start PostgreSQL with docker compose"
	@echo "  docker-down      Stop PostgreSQL"
	@echo "  help             Show this help"
	@echo ""
	@echo "Environment variables:"
	@echo "  DATABASE_URL     PostgreSQL connection string"
	@echo "  BINANCE_API_KEY  Binance API key"
	@echo "  BINANCE_SECRET_KEY Binance secret key"

.DEFAULT_GOAL := build