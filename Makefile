.PHONY: install install-dev test test-cov lint format type-check check worker-dev worker-deploy dashboard-dev dashboard-build clean help

PYTHON ?= python3
PIP ?= pip3

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install production dependencies
	$(PIP) install -e .

install-dev: ## Install production + development dependencies
	$(PIP) install -e ".[dev]"

test: ## Run the test suite
	$(PYTHON) -m pytest tests/ -v

test-cov: ## Run tests with coverage
	$(PYTHON) -m pytest tests/ --cov=fplbot --cov-report=term-missing

lint: ## Run ruff linting
	$(PYTHON) -m ruff check fplbot tests/

format: ## Format code with black and ruff
	$(PYTHON) -m black fplbot tests/
	$(PYTHON) -m ruff check --fix fplbot tests/

type-check: ## Run mypy type checking
	$(PYTHON) -m mypy fplbot

check: lint type-check test ## Run all checks (what CI runs)

worker-dev: ## Run the Cloudflare Worker locally
	npx wrangler dev

worker-deploy: ## Deploy the Cloudflare Worker
	npx wrangler deploy

dashboard-dev: ## Run the dashboard dev server
	cd dashboard && npm run dev

dashboard-build: ## Build the dashboard for deployment
	cd dashboard && npm run build

clean: ## Remove build artifacts and caches
	rm -rf build/ dist/ *.egg-info/ .eggs/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache/ .mypy_cache/ htmlcov/ .coverage
