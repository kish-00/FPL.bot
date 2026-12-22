.PHONY: install install-dev test lint format clean run-notebooks help

PYTHON ?= python3
PIP ?= pip3

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install production dependencies
	$(PIP) install -r requirements.txt

install-dev: ## Install production + development dependencies
	$(PIP) install -r requirements-dev.txt

test: ## Run the test suite
	$(PYTHON) -m pytest tests/ -v

lint: ## Run ruff linting
	$(PYTHON) -m ruff check src/ tests/

format: ## Format code with black and ruff
	$(PYTHON) -m black src/ tests/
	$(PYTHON) -m ruff check --fix src/ tests/

type-check: ## Run mypy type checking
	$(PYTHON) -m mypy src/

clean: ## Remove build artifacts and caches
	rm -rf build/ dist/ *.egg-info/ .eggs/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache/ .mypy_cache/ htmlcov/ .coverage

run-notebooks: ## Execute all notebooks (requires papermill)
	$(PYTHON) -m papermill notebooks/single_period.ipynb /tmp/single_period_out.ipynb
	$(PYTHON) -m papermill notebooks/goalkeeper_problem.ipynb /tmp/gk_out.ipynb
