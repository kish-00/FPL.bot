# FPL.bot Architecture

## Overview

FPL.bot is a Fantasy Premier League optimization suite. It fetches live data
from the official FPL API, solves squad-selection MILPs with the open-source
CBC solver (via the `mip` Python package), trains ML models for expected-points
prediction, and ships a React dashboard plus a Cloudflare Worker data pipeline.

```
┌──────────────────────────┐      ┌────────────────────────────┐
│ Cloudflare Worker        │      │ Python package (fplbot/)   │
│ fplbot-data-pipeline     │◄────►│  data → optimize → ml      │
│ (cron refresh + REST)    │      │  transfers / draft         │
└──────────┬───────────────┘      └────────────┬───────────────┘
           │                                   │
           ▼                                   ▼
┌──────────────────────────┐      ┌────────────────────────────┐
│ KV (cached FPL data)     │      │ React dashboard (Pages)    │
└──────────────────────────┘      └────────────────────────────┘
```

## Directory layout

```
FPL.bot/
├── fplbot/                  # Python package (canonical)
│   ├── config.py            # pydantic-settings configuration
│   ├── core/models.py       # Player, Team, Squad, Fixture, OptimizationResult
│   ├── data/
│   │   ├── fetcher.py       # FPL API client + Worker fallback
│   │   └── cloudflare.py    # Cloudflare Worker client
│   ├── optimize/
│   │   ├── single_period.py # 1-GW squad MILP (mip + CBC)
│   │   └── multi_gw.py      # N-GW MILP: transfers, chips, captaincy
│   ├── ml/                  # Features, models, training, inference
│   ├── transfers.py         # Transfer recommender
│   ├── draft.py             # Snake-draft optimizer (VBD)
│   └── cli/main.py          # Typer CLI entrypoint
├── src/                     # Cloudflare Worker (TypeScript)
├── dashboard/               # React + Vite + Tailwind frontend
├── tests/                   # pytest suite
├── data/                    # Local data (input.csv)
├── notebooks/               # Original exploratory notebooks
├── docs/                    # Documentation
├── pyproject.toml           # Python package metadata
├── wrangler.jsonc           # Worker configuration
└── .github/workflows/ci.yml # GitHub Actions CI
```

## Data flow

1. `fplbot.data.fetcher.FPLClient` calls
   `https://fantasy.premierleague.com/api/bootstrap-static/` and caches the
   JSON on disk. If `FPLBOT_WORKER_URL` is set, the Cloudflare Worker is
   queried first and the direct API is the fallback.
2. Raw JSON is converted into `Player`, `Team`, `Fixture`, and `Gameweek`
   models (`fplbot.core.models`).
3. `fplbot.optimize.*` solves the squad/lineup/transfer MILP with `mip`+CBC.
   Chips (bench boost, triple captain) are evaluated in post-processing.
4. `fplbot.ml.*` builds features from the same data and trains
   scikit-learn models (xP, minutes, price change), optionally exported to
   ONNX for cheap inference.
5. `fplbot.transfers` and `fplbot.draft` sit on top of the optimizer for
   weekly recommendations and draft-league picks.
