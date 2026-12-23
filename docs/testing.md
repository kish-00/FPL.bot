# Testing Locally

There are two ways to "test out" FPL.bot: trying the CLI against live FPL data, and running the automated checks used by CI.

## 1. Smoke-test the CLI

```bash
pip install -e ".[dev]"
fplbot --help
fplbot gameweeks
fplbot players --limit 5
fplbot optimize --single --budget 100
fplbot optimize --horizon 3 --budget 100 --time-limit 60
```

These commands fetch live data from the FPL API and cache it in `.cache/` for one hour, so repeated runs are fast. See [Quickstart](quickstart.md) and the [CLI reference](cli-reference.md) for more.

## 2. Run the automated test suite

```bash
pytest tests -v                 # or: make test
pytest tests --cov=fplbot --cov-report=term-missing   # or: make test-cov
```

The suite has **34 tests** across:

| File | Covers |
|---|---|
| `tests/test_core.py` | Pydantic models and validation |
| `tests/test_optimize.py` | Single-GW solver constraints and squad validity |
| `tests/test_multi_gw.py` | Multi-GW plans, transfers, budget carryover, chips |
| `tests/test_transfers.py` | Transfer recommendations and cost analysis |
| `tests/test_draft.py` | Snake-draft VORP and roster balance |
| `tests/test_ml.py` | Feature engineering, training, inference |
| `tests/test_cli.py` | Typer CLI help and smoke commands |

Core tests build synthetic `Player` objects and DataFrames, so they **run offline** with no FPL account or credentials. The two CLI smoke tests tolerate a failed network call (`exit_code in (0, 1)`), so CI stays green even if the FPL API is down.

## 3. Run the full CI check set

`make check` runs everything CI enforces on Python:

```bash
make lint        # ruff check fplbot tests/
make type-check  # mypy fplbot
make test        # pytest tests -v
make check       # all three above
make format      # black + ruff --fix when you need to reformat
```

JavaScript / TypeScript checks:

```bash
npm install && npm run typecheck          # Cloudflare Worker (tsc --noEmit)
cd dashboard && npm install && npm run build
```

## 4. Local Worker & dashboard

```bash
make worker-dev      # wrangler dev (local Worker on http://127.0.0.1:8787)
make dashboard-dev   # Vite dev server
make dashboard-build # production bundle in dashboard/dist
```

To point the dashboard at your local Worker, run `VITE_WORKER_URL=http://127.0.0.1:8787 npm run dev` inside `dashboard/`. Local `wrangler dev` uses the KV binding from `wrangler.jsonc`; see [Deployment](deployment.md) for setup details.

> **Note:** `package.json` at the repo root does not define a JS test suite (`npm test` intentionally fails); Worker correctness is checked by `npm run typecheck`, and the Python suite covers the optimization and ML logic.

## 5. Writing new tests

Use synthetic data rather than live API calls:

```python
from fplbot.core.models import Player
from fplbot.optimize.single_period import solve_single_period


def test_my_invariant() -> None:
    players = [
        Player(
            id=i,
            web_name=f"P{i}",
            first_name="Test",
            last_name=str(i),
            team_name=f"Team{i % 10}",
            position="MID",  # type: ignore[arg-type]
            price=5.0,
            now_cost=50,
            element_type=3,
            team_id=i % 10,
            ep_next=4.0,
        )
        for i in range(1, 25)
    ]
    result = solve_single_period(budget=100.0, players=players, solver="cbc")
    assert len(result.starting_11) == 11
```

See `tests/test_optimize.py` for a helper that generates a balanced four-position player pool.

For CLI tests, use `typer.testing.CliRunner` and monkeypatch `fplbot.data.fetcher.fetch_players` to keep them deterministic. See [CONTRIBUTING.md](../CONTRIBUTING.md) for style and PR requirements.
