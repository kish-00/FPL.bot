# FPL.bot

A Fantasy Premier League optimization toolkit. Analyze player and team data,
automate squad selection, and solve FPL optimization problems using
[sasoptpy](https://github.com/sassoftware/sasoptpy) and the
[CBC](https://github.com/coin-or/Cbc) open-source solver.

**Language:** Python

## Features

- **Data pipeline:** Fetches `bootstrap-static` from the official FPL API and
  merges players, teams, and element types into a modeling-ready DataFrame.
- **Single-period squad optimization:** Select a 15-player squad and 11-player
  starting lineup within budget, maximizing expected points, with captain /
  vice-captain, position limits (2 GK / 5 DEF / 5 MID / 3 FWD), and max-3-per-
  team constraints.
- **Goalkeeper selection:** Choose a starting GK and a bench GK under a GK
  sub-budget.
- **CLI:** `fpl-bot single-period` and `fpl-bot goalkeeper` subcommands.
- **Notebooks:** Exploratory Jupyter notebooks under `notebooks/`.

## Project status

| Component | Status |
|-----------|--------|
| Data fetch + merge | ✅ Implemented (`src/fpl_bot/data.py`) |
| Single-period model | ✅ Implemented (`src/fpl_bot/optimization/single_period.py`) |
| Goalkeeper model | ✅ Implemented (`src/fpl_bot/optimization/goalkeeper.py`) |
| CLI | 🔧 Skeleton (`src/fpl_bot/cli.py` — solver wiring pending) |
| Tests | ✅ `tests/test_data.py`, `tests/test_optimization.py` |
| CI | ✅ GitHub Actions (Python 3.9/3.10/3.11) |

## Quick start

```bash
# 1. Clone and enter the repo
git clone https://github.com/kish-00/FPL.bot.git
cd FPL.bot

# 2. Create a virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# 3. Run the test suite
make test

# 4. Run the CLI (solver wiring is a TODO — see cli.py)
python -m fpl_bot.cli single-period --budget 100
python -m fpl_bot.cli goalkeeper

# 5. Lint and format
make lint
make format
```

### Using the Python API directly

```python
from fpl_bot.config import FPLConfig
from fpl_bot.data import get_merged_data
from fpl_bot.optimization import solve_single_period_fpl

config = FPLConfig(budget=100.0, solver="cbc")
data = get_merged_data(config)

result = solve_single_period_fpl(
    merged_data=data["merged_data"],
    team_data=data["team_data"],
    type_data=data["type_data"],
    budget=config.budget,
    solver=config.solver,
)

print("Squad:", result["squad"])
print("Lineup:", result["lineup"])
print("Captain:", result["captain"])
print("Objective:", result["objective"])
```

## Repository layout

```
FPL.bot/
├── .github/workflows/ci.yml     # GitHub Actions CI
├── .gitignore                   # Git ignore rules
├── .env.example                 # Environment variable template
├── Makefile                     # Common tasks (test, lint, format, ...)
├── README.md                    # This file
├── pyproject.toml               # Package metadata + dependencies
├── requirements.txt             # Production dependencies
├── requirements-dev.txt         # Dev + test dependencies
├── docs/architecture.md         # Architecture and data flow
├── data/input.csv               # Local player data sample
├── notebooks/                   # Jupyter notebooks
│   ├── single_period.ipynb
│   └── goalkeeper_problem.ipynb
├── src/fpl_bot/                 # Main package
│   ├── __init__.py
│   ├── config.py                # Env-based configuration
│   ├── data.py                  # FPL API fetch + merge
│   ├── cli.py                   # Command-line interface
│   └── optimization/
│       ├── __init__.py
│       ├── single_period.py     # 15-player squad optimizer
│       └── goalkeeper.py        # GK starter/bench selector
└── tests/                       # pytest suite
    ├── test_data.py
    └── test_optimization.py
```

## Configuration

Copy `.env.example` to `.env` and adjust:

```
FPL_API_BASE_URL=https://fantasy.premierleague.com/api
FPL_REQUEST_TIMEOUT=30
FPL_SOLVER=cbc
FPL_BUDGET=100.0
FPL_MAX_GW=38
FPL_LOG_LEVEL=INFO
```

## Development

```bash
make install-dev   # install dev dependencies
make test          # run pytest
make lint          # ruff check
make format        # black + ruff --fix
make type-check    # mypy
make clean         # remove caches and build artifacts
```

## Requirements

- Python ≥ 3.9
- `pandas`, `numpy`, `requests`, `python-dotenv`
- `sasoptpy>=1.0.5a0` (for the optimization models)
- CBC solver (bundled with sasoptpy or available via `pip install sasoptpy`)

## License

Apache 2.0
