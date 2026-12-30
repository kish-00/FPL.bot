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
make test                        # 147 tests, no network needed
```

> **If you moved the repo folder after creating `.venv`:** virtual environments store absolute paths. Recreate `.venv` (`python3 -m venv .venv`) if `fplbot` fails with a "bad interpreter" error.

## 3. Your first commands

Each command fetches live data from the official FPL API (`bootstrap-static` / `fixtures`) and caches responses in `.cache/` for one hour.

```bash
# Build an optimal draft squad for the next gameweek
fplbot draft --budget 100

# Recommend transfers for a gameweek
fplbot transfers 17

# Optimize chip timing across the season
fplbot chips

# Recommend a captain for a gameweek
fplbot captain 17

# Full end-to-end agent workflow (draft + transfers + chips + captain)
fplbot full 17 --budget 100

# Run the agent and publish the plan to the public Worker
fplbot agent plan --gameweek 17 --confirm
```

Each command fetches live data from the official FPL API (`bootstrap-static` / `fixtures`) and caches responses in `.cache/` for one hour. The agent is recommend-first: use `--confirm` to publish the plan to the Worker.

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
| Solver takes too long | N/A — the CLI uses the agent workflow; see the agent docs |
| Dashboard shows "—" / health check fails | Check that the Worker URL is reachable and CORS is enabled (the Worker sets `Access-Control-Allow-Origin: *`) |

Next: [CLI reference](cli-reference.md) · [Testing locally](testing.md)
