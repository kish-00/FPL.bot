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
| Transfer planning with FT tracking | ✅ Implemented |
| Chip support (wildcard, FH, BB, TC) | 🔲 Planned (Phase 3) |
| Live FPL API data fetching | ✅ Implemented |
| ML player predictions | 🔲 Planned (Phase 4) |
| Cloudflare Workers API | 🔲 Planned (Phase 5) |
| Cloudflare Pages dashboard | 🔲 Planned (Phase 5) |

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
- **Storage:** KV + R2 (1 GB / 10 GB free)
- **ML:** Workers AI (10M req/mo free) with ONNX models

See `AGENTS.md` for the phased rollout plan.

## License

MIT
