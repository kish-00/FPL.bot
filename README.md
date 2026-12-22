# FPL.bot

A Fantasy Premier League optimization suite — build optimal squads, plan transfers across multiple gameweeks, and get ML-powered player predictions. Built for the free tier: **Python + CBC solver + Cloudflare Workers/Pages**.

```
pip install -e .
fplbot optimize --budget 100 --horizon 3
fplbot players --position MID --max-price 8.0
fplbot gameweeks
```

## Project structure

```
FPL.bot/
├── pyproject.toml          # Package config + dependencies
├── .env.example            # Copy to .env and customise
├── requirements.txt        # Legacy pip requirements
├── README.md               # You are here
├── fplbot/
│   ├── __init__.py
│   ├── config.py           # Pydantic settings (.env + env vars)
│   ├── core/
│   │   ├── __init__.py
│   │   └── models.py       # Player, Team, Squad, Fixture, OptimizationResult
│   ├── data/
│   │   ├── __init__.py
│   │   └── fetcher.py      # FPL API client + data loading
│   ├── optimize/
│   │   ├── __init__.py
│   │   ├── single_period.py   # 1-GW squad optimisation (CBC via sasoptpy)
│   │   └── multi_gw.py        # N-GW horizon with transfers & chips
│   └── cli/
│       ├── __init__.py
│       └── main.py          # Typer CLI (optimize, players, gameweeks, fixtures)
├── tests/
│   ├── test_core.py
│   ├── test_optimize.py
│   └── test_cli.py
├── data/
│   └── input.csv           # Legacy static player data
├── notebooks/
│   ├── single_period.ipynb
│   └── goalkeeper problem.ipynb
└── .github/workflows/ci.yml
```

## Features

| Feature | Status |
|---------|--------|
| Single-GW squad optimization (CBC) | ✅ Implemented |
| Multi-GW horizon planning | ✅ Implemented |
| Transfer recommendations (position-aware, FT-aware) | ✅ Implemented |
| Chip support (wildcard, FH, BB, TC) | ✅ Bench Boost + Triple Captain applied; WC/FH are plan options only |
| Live FPL API data fetching | ✅ Implemented |
| ML player predictions (xP, minutes, price change) | ✅ Implemented |
| Draft league (snake) optimizer | ✅ Implemented |
| Cloudflare Worker data pipeline | ✅ Deployed (`fplbot-data-pipeline`) |
| Cloudflare Pages dashboard | ✅ Implemented (React + Vite) |

## CLI commands

```bash
fplbot optimize [--single] [--horizon N] [--budget 100] [--chips ...] [--use-ml]
fplbot players [--position GK|DEF|MID|FWD] [--max-price X] [--min-xp Y]
fplbot gameweeks
fplbot fixtures
fplbot transfers [--horizon N] [--max-transfers 2]
fplbot draft [--teams 10] [--my-team 3] [--rounds 15]
fplbot train-ml [--format pkl|onnx]
fplbot ml-predict [--limit 20]
```

## Development

```bash
# Install with dev tools
pip install -e ".[dev]"

# Run linters
ruff check fplbot tests
black --check fplbot tests
mypy fplbot

# Run tests
pytest tests -v

# Run the optimizer
fplbot optimize --budget 100 --horizon 3 --single

# Browse players
fplbot players --position FWD --min-xp 4.0
```

## Deployment (free tier)

- **API:** Cloudflare Workers (100k req/day free)
- **Frontend:** Cloudflare Pages (500 builds/mo free)
- **Storage:** KV (1 GB free)
- **ML:** Local scikit-learn / ONNX models (no API costs)

### Deploy the Worker

```bash
npx wrangler deploy          # uses wrangler.jsonc
```

### Deploy the dashboard

```bash
cd dashboard && npm install && npm run build
npx wrangler pages deploy dist --project-name fplbot-dashboard
```

### Point the Python client at the Worker (optional)

The client uses the Cloudflare Worker when `FPLBOT_WORKER_URL` is set,
otherwise it calls the FPL API directly:

```bash
export FPLBOT_WORKER_URL="https://fplbot-data-pipeline.fpl-bot.workers.dev"
```

## License

Apache-2.0
