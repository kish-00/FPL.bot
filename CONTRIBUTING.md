# Contributing to FPL.bot

Thanks for helping improve FPL.bot! This guide covers local setup, coding conventions, tests, and how to get a pull request merged.

## Quick orientation

- **Python package (`fplbot/`):** data fetching, MILP optimization, ML, transfers, draft, CLI.
- **Cloudflare Worker (`src/`):** TypeScript data pipeline, cron refreshes, REST API, KV caching.
- **Dashboard (`dashboard/`):** React + Vite + Tailwind frontend.
- **Tests (`tests/`):** pytest suite built on synthetic data (no FPL account or network required for core tests).

New here? Start with the [Quickstart](docs/quickstart.md) and [Architecture](docs/architecture.md).

## 1. Set up your development environment

```bash
# Python 3.10+
python3 -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# Optional: ONNX export for ML models and local docs site
pip install -e ".[dev,ml,docs]"

# Node 20+ (Worker typechecking and dashboard)
npm install
cd dashboard && npm install && cd ..
```

Copy `.env.example` to `.env` if you want to customise defaults; none of the settings are required for local development.

Run `make help` to see all available tasks.

## 2. Verify your setup

```bash
make check          # ruff + mypy + pytest (matches CI)
make test-cov       # pytest with coverage report
npm run typecheck   # Worker TypeScript check
npm --prefix dashboard run build   # dashboard production build
```

The Python tests construct synthetic `Player` and `DataFrame` fixtures, so they run offline. Two CLI smoke tests tolerate a network failure; if you are offline, they still pass.

## 3. Coding conventions

### Python

- Target **Python 3.10+** (`X | None` union syntax, `from __future__ import annotations`).
- **Type-annotate all functions** — `mypy fplbot` runs with `disallow_untyped_defs = true`.
- **Format with Black** (line length 100) and **lint with Ruff** (`ruff check fplbot tests`).
- Keep imports sorted (`ruff` `I` rules) and use lazy imports in CLI commands only when needed to keep startup fast.
- Prefer `fplbot.core.models` dataclasses/Pydantic models over raw dicts at module boundaries.
- Add a short module/function docstring explaining non-obvious behavior, especially for solver constraints and feature engineering.
- Never commit `.env`, trained model binaries (`models/*.pkl`, `models/*.onnx`), or cached API data.

### TypeScript / React

- Keep the Worker compatible with `tsconfig.json` and run `npm run typecheck` before opening a PR.
- Dashboard components live under `dashboard/src/components/` and routes under `dashboard/src/pages/`; register new routes in `dashboard/src/App.jsx`.
- Use `dashboard/src/lib/api.ts` for Worker calls so `VITE_WORKER_URL` works consistently.

## 4. Tests

Add or update tests for every behavior change:

| Area | Test file |
|---|---|
| Models & validation | `tests/test_core.py` |
| Single-GW optimizer | `tests/test_optimize.py` |
| Multi-GW optimizer & chips | `tests/test_multi_gw.py` |
| Transfer recommender | `tests/test_transfers.py` |
| Draft optimizer | `tests/test_draft.py` |
| ML features, training, inference | `tests/test_ml.py` |
| CLI commands | `tests/test_cli.py` |

Guidelines:

- Generate small synthetic player pools with `fplbot.core.models.Player` instead of calling the live FPL API.
- Use `typer.testing.CliRunner` for CLI tests and mock `fetch_players` / `get_cloudflare_client` when a command would otherwise hit the network.
- Assert on solver invariants (squad composition, budget, positions, chip exclusivity), not just exit codes.

## 5. Commit & pull request workflow

1. Create a branch from `main`: `git checkout -b feat/my-change`.
2. Make focused changes and add tests.
3. Run `make check` (and `npm run typecheck` / dashboard build if you touched JS/TS).
4. Commit with a clear, imperative message (e.g. `Add fixture difficulty weighting to single-GW model`).
5. Push and open a PR against `main`, filling in the PR template:
   - **What changed** and **why**
   - **How you tested it** (commands + results)
   - Any related issue (`Closes #123`)
   - Screenshots for dashboard/UI changes

CI runs `ruff`, `black --check`, `mypy`, `pytest` (with coverage), and Worker TypeScript typechecking on every push and PR. PRs also get a Cloudflare Pages preview deployment when `CLOUDFLARE_API_TOKEN` is configured.

### Good first contributions

- Improve documentation, examples, or error messages.
- Add CLI tests that mock network calls.
- Add fixture-aware features to the ML pipeline.
- Improve dashboard states (loading, empty, error) and accessibility.

## 6. Reporting bugs and requesting features

Open an issue using the appropriate template ([bug report](.github/ISSUE_TEMPLATE/bug_report.md), [feature request](.github/ISSUE_TEMPLATE/feature_request.md)) and include:

- Your Python/Node version and OS.
- The exact command or code snippet and full output/traceback.
- Whether you were using the direct FPL API or `FPLBOT_WORKER_URL`.

Please be respectful and constructive in issues, PR reviews, and discussions.

## License

By contributing, you agree that your contributions will be licensed under the project's [Apache-2.0 license](LICENSE).
