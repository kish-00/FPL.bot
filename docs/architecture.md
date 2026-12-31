# Architecture

FPL.bot fetches live data from the official Fantasy Premier League API, solves squad-selection MILPs with the open-source CBC solver (via `mip`), trains local ML models for expected-points/minutes/price-change prediction, and ships a React dashboard plus a Cloudflare Worker data pipeline.

For installation and usage, start with the [Quickstart](quickstart.md); for configuration see [Configuration](configuration.md).

## High-level overview

```text
┌──────────────────────────┐      ┌────────────────────────────┐
│ Cloudflare Worker        │      │ Python package (fplbot/)   │
│ fplbot-data-pipeline     │◄────►│  data → optimize → ml      │
│ (scheduled refresh + REST│      │  transfers / draft / cli   │
│  via external scheduler) │      └────────────┬───────────────┘
└──────────┬───────────────┘                 │
           │                                  │
           ▼                                  ▼
┌──────────────────────────┐      ┌────────────────────────────┐
│ KV (cached FPL data)     │      │ React dashboard (Workers)  │
└──────────────────────────┘      └────────────────────────────┘
```

## Directory layout

```text
FPL.bot/
├── fplbot/                  # Python package (canonical)
│   ├── config.py            # pydantic-settings configuration
│   ├── core/models.py       # Player, Team, Squad, Fixture, OptimizationResult
│   ├── data/
│   │   ├── fetcher.py       # FPL API client + disk cache + JSON → models
│   │   └── cloudflare.py    # Worker client with direct-API fallback
│   ├── optimize/
│   │   ├── single_period.py # 1-GW squad MILP (mip + CBC)
│   │   └── multi_gw.py      # N-GW MILP: transfers, chips, captaincy
│   ├── ml/                  # features.py, models.py, training.py, inference.py
│   ├── transfers.py         # Weekly transfer recommender
│   ├── draft.py             # Snake-draft optimizer (VBD / VORP)
│   └── cli/main.py          # Typer CLI entrypoint
├── src/                     # Cloudflare Worker (TypeScript)
├── dashboard/               # React + Vite + Tailwind frontend
├── tests/                   # pytest suite (synthetic data)
├── data/                    # Local data (legacy input.csv)
├── notebooks/               # Original exploratory notebooks
├── models/                  # Trained ML artifacts (git-ignored)
├── docs/                    # Guides
├── pyproject.toml           # Python package metadata
├── wrangler.jsonc           # Worker configuration
├── Makefile                 # Dev shortcuts
└── .github/workflows/ci.yml # GitHub Actions CI + deploy
```

## Data flow

1. `fplbot.data.fetcher.fetch_players()` / `fetch_gameweeks()` / `fetch_fixtures()` call `CloudflareClient`. If `FPLBOT_WORKER_URL` is configured, the Worker is queried first, with automatic fallback to the direct FPL API (`https://fantasy.premierleague.com/api/bootstrap-static/` and `/fixtures/`). `FPLClient` caches raw JSON on disk in `.cache/` for one hour.
2. Raw JSON is converted into `Player`, `Gameweek`, and `Fixture` models (`fplbot.core.models`; FPL's `GKP` is normalized to `GK`, `now_cost` tenths to `price` in £m).
3. `fplbot.optimize.single_period.solve_single_period` maximizes `ep_next` (or ML xP with `use_ml=True`) subject to squad composition, valid formation, budget, and captain/vice-captain selection.
4. `fplbot.optimize.multi_gw.solve_multi_gameweek` solves an N-GW MILP with squad continuity, 1 free transfer per GW (rolling max 2), −4 point paid-transfer penalty, ITB carryover, and captaincy. Chip effects (Bench Boost, Triple Captain) are evaluated in post-processing; Wildcard and Free Hit are represented as plan options with one chip per GW and each chip usable once.
5. `fplbot.ml.*` builds features from player data, trains three scikit-learn models (`XPModel`, `MinutesModel`, `PriceChangeModel`), and can export them to ONNX. Model files are stored in `models/` and loaded by `ModelManager`.
6. `fplbot.transfers` builds on the multi-GW optimizer to produce specific out → in recommendations; `fplbot.draft` simulates a snake draft using value over replacement player (VORP) and positional scarcity.

## Cloudflare Worker (`src/`)

`wrangler.jsonc` configures the `fplbot-data-pipeline` Worker with `FPL_KV`.
Scheduling is handled outside the Worker (local cron or the GitHub Actions
scheduler in `.github/workflows/scheduler.yml`), not via `wrangler.jsonc` cron
triggers.

| Endpoint | Source |
|---|---|
| `GET /api/bootstrap` | Cached `/bootstrap-static/` |
| `GET /api/players` | `bootstrap.elements` |
| `GET /api/fixtures` | Cached `/fixtures/` |
| `GET /api/gameweeks` | `bootstrap.events` |
| `GET /api/price-changes` | Diff of current prices vs `price_snapshot` in KV |
| `GET /api/health` | `{ status: "ok", ts }` |

All responses include CORS headers (`Access-Control-Allow-Origin: *`). See [Deployment](deployment.md) for running and deploying the Worker.

## Dashboard (`dashboard/`)

React 18 + Vite + Tailwind CSS, routed in `dashboard/src/App.jsx`:

| Route | Page |
|---|---|
| `/` | Home — overview stats and health |
| `/squad` | Squad view |
| `/players` | Player explorer |
| `/gameweeks` | Gameweek schedule |
| `/transfers` | Transfer recommendations |

`dashboard/src/lib/api.ts` reads `VITE_WORKER_URL` (defaulting to the deployed Worker) and gracefully handles fetch errors.

## Configuration & extension points

- Add a CLI command in `fplbot/cli/main.py` and wrap a reusable function from `fplbot/`.
- Add optimizer constraints in `fplbot/optimize/` with matching invariant tests in `tests/`.
- Add Worker endpoints in `src/index.ts` and corresponding routes in `dashboard/src/`.

See the [CLI reference](cli-reference.md) for the development workflow and [Testing locally](testing.md) for verification commands.
