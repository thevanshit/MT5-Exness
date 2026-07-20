.PHONY: all build dev run clean test lint frontend frontend-deps docker-up docker-down
.PHONY: install install-dev python-test python-lint python-lint-fix python-clean python-dev

export PATH := /opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin

GO := go
NPM := npm
PYTHON := python3
PIP := pip3
BINARY_NAME := mt5-exness
VERSION := $(shell git describe --always --tags 2>/dev/null || echo "dev")
BUILD_TIME := $(shell date -u '+%Y-%m-%d_%H:%M:%S')

FRONTEND_DIR := frontend
BACKEND_DIR := backend
PYTHON_DIR := .
DIST_DIR := $(FRONTEND_DIR)/dist
BINARY := $(BACKEND_DIR)/$(BINARY_NAME)

all: build

# ---- Frontend ----
frontend-deps:
	cd $(FRONTEND_DIR) && $(NPM) install

frontend-build: frontend-deps
	cd $(FRONTEND_DIR) && $(NPM) run build

# ---- Go Backend (legacy) ----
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

# ---- Python Backend (new) ----
install: $(PYTHON_DIR)/requirements.txt
	$(PIP) install -r $(PYTHON_DIR)/requirements.txt

install-dev: install
	$(PIP) install -e "$(PYTHON_DIR)[dev]"

python-dev:
	cd $(PYTHON_DIR) && uvicorn mt5_exness.api.main:app --reload --host 0.0.0.0 --port 8000

python-test:
	cd $(PYTHON_DIR) && $(PYTHON) -m pytest tests/ -v --cov=mt5_exness --cov-report=term-missing

python-lint:
	cd $(PYTHON_DIR) && $(PYTHON) -m ruff check mt5_exness/ tests/

python-lint-fix:
	cd $(PYTHON_DIR) && $(PYTHON) -m ruff check --fix mt5_exness/ tests/

python-typecheck:
	cd $(PYTHON_DIR) && $(PYTHON) -m mypy mt5_exness/

python-clean:
	cd $(PYTHON_DIR) && rm -rf build/ dist/ *.egg-info .mypy_cache/ .ruff_cache/ .coverage htmlcov/
	find $(PYTHON_DIR) -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find $(PYTHON_DIR) -type f -name "*.pyc" -delete

# ---- Docker ----
docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

# ---- Clean ----
clean:
	rm -f $(BINARY)
	rm -rf $(DIST_DIR)
	$(MAKE) python-clean

# ---- Test ----
test:
	cd $(BACKEND_DIR) && $(GO) test ./... -v -count=1
	$(MAKE) python-test

# ---- Lint ----
lint:
	cd $(BACKEND_DIR) && $(GO) vet ./...
	cd $(BACKEND_DIR) && $(GO) fmt ./...
	$(MAKE) python-lint

help:
	@echo "MT5-Exness Trading Terminal - Build System"
	@echo ""
	@echo "Available targets:"
	@echo "  all              Build everything (frontend + backend)"
	@echo "  build            Same as all"
	@echo "  frontend-deps    Install npm dependencies"
	@echo "  frontend-build   Build frontend only"
	@echo "  backend-build    Build Go backend binary only"
	@echo "  run              Build and run the terminal"
	@echo "  dev              Run frontend dev server + Go backend"
	@echo "  dev-backend-only Run Go backend only"
	@echo ""
	@echo "Python targets (new):"
	@echo "  install          Install Python dependencies"
	@echo "  install-dev      Install Python dev dependencies (editable)"
	@echo "  python-dev       Run FastAPI dev server with hot reload"
	@echo "  python-test      Run Python test suite with coverage"
	@echo "  python-lint      Lint Python code with ruff"
	@echo "  python-lint-fix  Auto-fix Python lint issues"
	@echo "  python-typecheck Type-check Python code with mypy"
	@echo "  python-clean     Remove Python build artifacts"
	@echo ""
	@echo "Docker:"
	@echo "  docker-up        Start PostgreSQL with docker compose"
	@echo "  docker-down      Stop PostgreSQL"
	@echo ""
	@echo "Utility:"
	@echo "  clean            Remove all build artifacts"
	@echo "  test             Run all tests (Go + Python)"
	@echo "  lint             Run all linters (Go + Python)"
	@echo "  help             Show this help"

.DEFAULT_GOAL := help