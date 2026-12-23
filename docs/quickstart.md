# Quickstart

This guide takes you from a fresh clone to running the optimizer and dashboard. You do **not** need an FPL account, API key, or Cloudflare account to use the CLI locally.

## 1. Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ | CBC solver binaries are bundled with `mip` |
| Node.js / npm | 20+ | Only needed for the Worker and dashboard |
| Internet access | — | Needed for live FPL data; tests run offline |

## 2. Install

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
```

For development tools (tests, linting, type checking):

```bash
pip install -e ".[dev]"
```

For ONNX model export and the local documentation site:

```bash
pip install -e ".[dev,ml,docs]"
mkdocs serve                     # browse docs at http://127.0.0.1:8000
```

Verify the installation:

```bash
fplbot --help
make test                        # 34 tests, no network needed
```

> **If you moved the repo folder after creating `.venv`:** virtual environments store absolute paths. Recreate `.venv` (`python3 -m venv .venv`) if `fplbot` fails with a "bad interpreter" error.

## 3. Your first commands

Each command fetches live data from the official FPL API (`bootstrap-static` / `fixtures`) and caches responses in `.cache/` for one hour.

```bash
# See what data is available
fplbot gameweeks
fplbot fixtures
fplbot players --position MID --max-price 8.0 --min-xp 4.0 --limit 15

# Solve the best 15-man squad + Starting XI for the next gameweek
fplbot optimize --single --budget 100

# Plan 3 gameweeks ahead (transfers, captaincy, chips)
fplbot optimize --horizon 3 --budget 100 --time-limit 60
```

The single-gameweek optimizer maximizes expected points (`ep_next`) subject to FPL rules: 15 players (2 GK, 5 DEF, 5 MID, 3 FWD), a valid 11-player formation, and a £100m budget by default. It prints the captain, vice-captain, Starting XI, and bench.

## 4. Try the extra features

```bash
# Transfer suggestions (demo: uses the first 15 players as a placeholder squad)
fplbot transfers --horizon 3 --max-transfers 2

# Snake draft simulator with value-over-replacement (VORP) picks
fplbot draft --teams 10 --my-team 3 --rounds 15

# Train local ML models (saves to models/) and view predictions
fplbot train-ml
fplbot ml-predict --limit 20

# Let the optimizer use ML xP instead of FPL's ep_next
fplbot optimize --single --use-ml
```

> **About ML models:** `train-ml` trains on current-season FPL data using `ep_next` as the target proxy; it is an experimental feature, not a replacement for FPL's projections. Trained `.pkl`/`.onnx` files are git-ignored. To export ONNX models, install the `ml` extra first (`pip install -e ".[ml]"`).

## 5. Optional: configure `.env`

Copy `.env.example` to `.env` to change defaults (budget, horizon, solver time limit, log level, or an optional Cloudflare Worker URL). See [Configuration](configuration.md) for the full list.

## 6. Optional: run the web parts locally

```bash
# Cloudflare Worker data API (requires KV binding; see deployment guide)
make worker-dev

# Dashboard dev server (defaults to the deployed Worker URL)
make dashboard-dev
# Set VITE_WORKER_URL=http://127.0.0.1:8787 to point at your local Worker
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `fplbot: command not found` | Activate your virtualenv or install with `pip install -e .` |
| "bad interpreter" when running `fplbot` | The `.venv` path changed; recreate the virtualenv |
| Network / timeout errors from FPL API | Retry later; the FPL API can be rate-limited or unavailable during deadlines. If `FPLBOT_WORKER_URL` is set and unreachable, the client automatically falls back to the direct API |
| Stale player prices | Delete `.cache/bootstrap-static.json` to force a fresh fetch |
| `fplbot ml-predict` says "Run 'fplbot train-ml' first" | Train the models locally first (`fplbot train-ml`) |
| Solver takes too long | Lower `--horizon` or `--time-limit`, e.g. `fplbot optimize --horizon 2 --time-limit 30` |
| Dashboard shows "—" / health check fails | Check that the Worker URL is reachable and CORS is enabled (the Worker sets `Access-Control-Allow-Origin: *`) |

Next: [CLI reference](cli-reference.md) · [Testing locally](testing.md) · [Contributing](../CONTRIBUTING.md)
