.PHONY: help install test check lint deploy agent-squad agent-transfers agent-chips agent-captain agent-full

# Use the venv Python if present, fall back to system python3.
VENV_PYTHON ?= .venv/bin/python
PYTHON ?= $(if $(wildcard $(VENV_PYTHON)),$(VENV_PYTHON),python3)
PIP ?= pip3
RUFF ?= $(if $(wildcard $(VENV_PYTHON)),.venv/bin/ruff,ruff)

help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install Python dependencies
	$(PIP) install -e ".[dev]"
	playwright install chromium

test: ## Run test suite
	$(PYTHON) -m pytest tests/ -v

check: ## Lint and type-check
	$(RUFF) check .
	$(RUFF) format --check .

lint: check ## Alias for check

agent-squad: ## Run squad optimization agent
	$(PYTHON) -m fplbot.cli.main draft

agent-transfers: ## Run transfer recommendations agent
	$(PYTHON) -m fplbot.cli.main transfers

agent-chips: ## Run chip timing agent
	$(PYTHON) -m fplbot.cli.main chips

agent-captain: ## Run captain selection agent
	$(PYTHON) -m fplbot.cli.main captain

agent-full: ## Run full end-to-end agent workflow
	$(PYTHON) -m fplbot.cli.main full

deploy: ## Deploy Cloudflare Worker
	npx wrangler deploy

smoke-check: ## Smoke check the deployed dashboard + Worker API
	$(PYTHON) scripts/smoke_check.py

clean: ## Clean cache and build artifacts
	rm -rf .cache/ __pycache__/ *.egg-info build/ dist/

submission-package: ## Create submission package (excludes caches, state, env, node_modules, dist)
	@echo "Creating submission package..."
	@mkdir -p submission
	@rm -f submission/fpl-bot-agent.zip
	@zip -r submission/fpl-bot-agent.zip fplbot/ docs/ wrangler.jsonc dashboard/ README.md README_competition.md LICENSE SUBMISSION_CHECKLIST.md WAVE_A_SUMMARY.md WAVE_B_SUMMARY.md .env.example pyproject.toml Makefile tests/ agent-network.json \
		-x '*__pycache__*' -x '*.pyc' -x '*.pyo' -x '.env' -x 'storage_state.json' -x '.cache/*' -x '*/node_modules/*' -x 'dashboard/node_modules/*' -x 'dashboard/dist/*' -x 'dashboard/.wrangler/*' -x '.git/*' -x '.venv/*' -x 'worker-configuration.d.ts' -x '.wrangler/*' -x '.wrangler/**'
	@echo "Package created at submission/fpl-bot-agent.zip"
