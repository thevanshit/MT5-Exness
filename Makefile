.PHONY: all frontend frontend-deps frontend-build install install-dev dev
.PHONY: python-test python-lint python-lint-fix python-typecheck python-clean python-dev
.PHONY: clean help docker-up docker-down

export PATH := /opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:/usr/bin:/bin:/sbin:/usr/sbin

NPM := npm
PYTHON := python3
PIP := pip3

FRONTEND_DIR := frontend
PYTHON_DIR := .
DIST_DIR := $(FRONTEND_DIR)/dist

# ---- Frontend ----
frontend-deps:
	cd $(FRONTEND_DIR) && $(NPM) install

frontend-build: frontend-deps
	cd $(FRONTEND_DIR) && $(NPM) run build

all: install frontend-build

# ---- Python Backend ----
install: $(PYTHON_DIR)/requirements.txt
	$(PIP) install -r $(PYTHON_DIR)/requirements.txt

install-dev: install
	$(PIP) install -e "$(PYTHON_DIR)[dev]"

python-dev:
	cd $(PYTHON_DIR) && uvicorn mt5_exness.api.app:app --reload --host 0.0.0.0 --port 8000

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
	rm -rf $(DIST_DIR)
	$(MAKE) python-clean

# ---- Test ----
test: python-test

# ---- Lint ----
lint: python-lint

help:
	@echo "MT5-Exness Trading Automation"
	@echo ""
	@echo "Available targets:"
	@echo "  all              Install Python deps + build frontend"
	@echo "  frontend-deps    Install npm dependencies"
	@echo "  frontend-build   Build frontend only"
	@echo ""
	@echo "Python targets:"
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
	@echo "  test             Run Python tests"
	@echo "  lint             Lint Python code"
	@echo "  help             Show this help"

.DEFAULT_GOAL := help
