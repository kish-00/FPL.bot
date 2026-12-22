# FPL.bot Architecture

## Overview

FPL.bot is a Python toolkit for Fantasy Premier League squad selection. It
fetches live data from the official FPL API (`bootstrap-static`) and solves
optimization problems using [sasoptpy](https://github.com/sassoftware/sasoptpy)
with the [CBC](https://github.com/coin-or/Cbc) open-source solver.

## Directory layout

```
FPL.bot/
├── src/fpl_bot/          # Main package
│   ├── __init__.py       # Package exports
│   ├── config.py         # Runtime configuration (env-based)
│   ├── data.py           # FPL API fetch + merge logic
│   ├── cli.py            # Command-line entry point
│   └── optimization/     # Optimization models
│       ├── __init__.py
│       ├── single_period.py   # 15-player squad + lineup
│       └── goalkeeper.py      # GK starter vs bench
├── tests/                # pytest suite
├── notebooks/            # Jupyter notebooks (exploratory)
│   ├── single_period.ipynb
│   └── goalkeeper_problem.ipynb
├── data/                 # Local data (input.csv is tracked)
├── docs/                 # Documentation
├── pyproject.toml        # Package metadata + dependencies
├── requirements.txt      # Production dependencies
├── requirements-dev.txt  # Dev + test dependencies
├── Makefile              # Common tasks
└── .github/workflows/ci.yml  # GitHub Actions CI
```

## Data flow

1. `data.fetch_bootstrap()` calls `https://fantasy.premierleague.com/api/bootstrap-static/`
   and returns the raw JSON.
2. `data.get_merged_data()` merges elements with teams (and optionally a local
   `fplreview.csv`) into `merged_data`, `team_data`, `type_data`, and `next_gw`.
3. Optimization modules (`single_period.py`, `goalkeeper.py`) build sasoptpy
   models from those DataFrames and solve with CBC.
4. `cli.py` exposes `single-period` and `goalkeeper` subcommands.

## Key constraints modeled (single-period)

- Squad size: exactly 15 players
- Starting lineup: exactly 11 players (subset of squad)
- Captain / vice-captain: exactly 1 each, both in lineup, must differ
- Budget: total `now_cost` ≤ budget (in tenths of £m)
- Position limits: 2 GK, 5 DEF, 5 MID, 3 FWD
- Max 3 players from any single team

## Goalkeeper selection

- Exactly 1 starter and 1 bench GK (different players)
- Budget cap for the GK pair
- Objective: maximize expected points of the starter

## CI

GitHub Actions runs on Python 3.9, 3.10, and 3.11: lint (ruff), format check
(black), type check (mypy), and pytest.

## Extending

- Add a new optimizer: create `src/fpl_bot/optimization/<name>.py`, export it
  from `src/fpl_bot/optimization/__init__.py`, and add a CLI subcommand in
  `src/fpl_bot/cli.py`.
- Add a new config key: add a field to `FPLConfig` in `config.py` reading from
  `os.getenv` with a default.
