# FPL.bot

A Fantasy Premier League optimization suite: build an optimal 15-player squad, plan transfers and chips across multiple gameweeks, simulate a snake draft, and explore ML-powered player predictions.

Everything runs on the free tier: **Python + the CBC MILP solver + Cloudflare Workers/Pages**. No API keys or paid accounts are needed to try the CLI locally.

## Try it in 2 minutes

Requires **Python 3.10+**.

```bash
# 1. Install (from the repo root)
pip install -e .

# 2. See what commands are available
fplbot --help

# 3. Run your first optimization (uses live FPL data)
fplbot optimize --single --budget 100

# 4. Browse players and upcoming gameweeks
fplbot players --position MID --max-price 8.0 --limit 10
fplbot gameweeks

# 5. Plan several gameweeks ahead with transfers and chips
fplbot optimize --horizon 3 --budget 100 --time-limit 60
```

Example output from `fplbot optimize --single --budget 100`:

```text
Optimal Squad — optimal
Total expected points: 89.44
Total cost: £97.6m
Solve time: 0.22s

Captain: Barnes (Newcastle)
Vice-captain: Alysson (Aston Villa)
                    Starting XI
┃ Player        ┃ Pos ┃ Team        ┃ Price ┃   xP ┃
│ Alysson (VC)  │ MID │ Aston Villa │  £5.1 │ 8.40 │
│ ...           │ ... │ ...         │   ... │  ... │
         Bench
┃ Player ┃ Pos ┃ Price ┃
│ Raya   │ GK  │  £6.2 │
│ ...    │ ... │   ... │
```

> **Tip:** Use `fplbot <command> --help` for every option, or jump to the
> [CLI reference](docs/cli-reference.md) for copy-paste recipes.

## What you can do

| Capability | Command / Surface | Status |
|---|---|---|
| Single-gameweek squad & lineup optimizer (CBC MILP) | `fplbot optimize --single` | Implemented |
| Multi-gameweek planning with transfers, budget & captaincy | `fplbot optimize --horizon N` | Implemented |
| Chip planning (wildcard, free hit, bench boost, triple captain) | `fplbot optimize --chips ...` | Bench Boost & Triple Captain applied in post-processing; Wildcard & Free Hit are plan options |
| Automated transfer recommendations | `fplbot transfers` | Implemented (uses a placeholder squad — see note below) |
| Snake-draft optimizer (value over replacement) | `fplbot draft` | Implemented |
| ML predictions (xP, minutes, price change) | `fplbot train-ml`, `fplbot ml-predict`, `--use-ml` | Implemented |
| Live FPL data + local disk cache | `fplbot players`, `gameweeks`, `fixtures` | Implemented |
| Cloudflare Worker data pipeline + REST API | `src/`, `wrangler.jsonc` | Deployed (`fplbot-data-pipeline`) |
| React + Vite dashboard | `dashboard/` | Implemented (Cloudflare Pages) |

**Known limitation:** `fplbot transfers` cannot read your personal FPL team without FPL authentication, so the CLI demonstrates the workflow with the first 15 players as a placeholder squad. Call `recommend_transfers(current_squad=...)` from Python with your real squad to get personalized advice.

## Documentation

| Guide | What's inside |
|---|---|
| [Quickstart](docs/quickstart.md) | Step-by-step installation, first commands, troubleshooting |
| [CLI reference](docs/cli-reference.md) | Every command, flag, and practical recipe |
| [Configuration](docs/configuration.md) | `.env` settings, cache behavior, optional Worker URL |
| [Testing locally](docs/testing.md) | Run the offline test suite, linters, and local servers |
| [Architecture](docs/architecture.md) | Data flow, Python modules, Worker API, dashboard |
| [Deployment](docs/deployment.md) | Cloudflare Worker + Pages free-tier deployment |
| [Contributing](CONTRIBUTING.md) | Setup, code style, tests, PR workflow |

You can also browse the docs as a site: `pip install -e ".[docs]" && mkdocs serve`.

## Development shortcuts

```bash
pip install -e ".[dev]"   # install with pytest, ruff, black, mypy
make help                 # list all Makefile targets
make check                # lint + type-check + tests (same as CI)
make test                 # pytest tests -v
```

See [Testing locally](docs/testing.md) for details.

## Project structure

```text
FPL.bot/
├── README.md                 # Start here
├── CONTRIBUTING.md           # How to contribute
├── mkdocs.yml                # Local documentation site
├── pyproject.toml            # Package metadata, dependencies, lint config
├── Makefile                  # Common dev commands
├── .env.example              # Configuration template
├── wrangler.jsonc            # Cloudflare Worker config + cron triggers
├── fplbot/                   # Python package
│   ├── cli/main.py           # Typer CLI (all commands)
│   ├── config.py             # pydantic-settings configuration
│   ├── core/models.py        # Player, Team, Squad, Fixture, OptimizationResult
│   ├── data/
│   │   ├── fetcher.py        # FPL API client + disk cache + model conversion
│   │   └── cloudflare.py     # Worker client with direct-API fallback
│   ├── optimize/
│   │   ├── single_period.py  # 1-GW squad MILP (mip + CBC)
│   │   └── multi_gw.py       # N-GW MILP: transfers, chips, captaincy
│   ├── ml/                   # Features, models, training, inference
│   ├── transfers.py          # Weekly transfer recommender
│   └── draft.py              # Snake-draft optimizer (VBD / VORP)
├── src/                      # Cloudflare Worker (TypeScript)
├── dashboard/                # React + Vite + Tailwind frontend
├── tests/                    # pytest suite (synthetic data, works offline)
├── notebooks/                # Original exploratory notebooks
├── data/input.csv            # Legacy static player data
├── docs/                     # Guides and architecture docs
└── .github/workflows/ci.yml  # GitHub Actions CI + deploy
```

## Deployment (free tier)

- **API:** Cloudflare Workers (cron refresh + REST endpoints, KV cache)
- **Frontend:** Cloudflare Pages (React dashboard)
- **ML:** Local scikit-learn / ONNX models (no API costs)

```bash
npx wrangler deploy                                    # Worker
cd dashboard && npm install && npm run build
npx wrangler pages deploy dist --project-name fplbot-dashboard
```

See [Deployment](docs/deployment.md) for full instructions and optional `FPLBOT_WORKER_URL` / `VITE_WORKER_URL` wiring.

## Contributing & license

Bug reports, feature ideas, and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and quality checks. Licensed under [Apache-2.0](LICENSE).
