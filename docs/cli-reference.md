# CLI Reference

All commands are exposed through the `fplbot` entry point (Typer + Rich). Run `fplbot --help` or `fplbot <command> --help` for the always-current list of flags.

## `fplbot optimize`

Run the squad optimizer. Without `--single`, solves a multi-gameweek plan.

| Option | Default | Description |
|---|---|---|
| `--budget`, `-b` | `100.0` | Squad budget in £ millions |
| `--horizon`, `-H` | `3` | Number of gameweeks to plan (multi-GW mode) |
| `--solver`, `-s` | `cbc` | Solver backend (`mip` + CBC bundled) |
| `--single` | off | Optimize only the next gameweek |
| `--chips`, `-c` | `wildcard,freehit,bboost,tcaptain` | Comma-separated chips available in the plan |
| `--time-limit`, `-t` | `180` | Solver time limit in seconds |
| `--use-ml` | off | Use ML xP predictions instead of FPL `ep_next` |

```bash
fplbot optimize --single --budget 100
fplbot optimize --horizon 5 --budget 100 --time-limit 120
fplbot optimize --horizon 3 --chips wildcard,bboost --use-ml
```

**What the model enforces:** 15-player squad (2 GK / 5 DEF / 5 MID / 3 FWD), valid 11-player starting formation, budget cap, captain/vice-captain selection, and (in multi-GW mode) transfer limits with −4 point penalties beyond free transfers, rolling free transfers, ITB carryover, and one chip per gameweek. Bench Boost and Triple Captain are evaluated in post-processing; Wildcard and Free Hit are represented as plan options.

## `fplbot players`

Browse and filter players, sorted by `ep_next` descending.

| Option | Default | Description |
|---|---|---|
| `--position`, `-p` | all | `GK`, `DEF`, `MID`, or `FWD` (case-insensitive) |
| `--max-price` | none | Maximum price in £m |
| `--min-xp` | none | Minimum `ep_next` |
| `--limit`, `-l` | `20` | Max rows to display |

```bash
fplbot players --position MID --max-price 8.0 --limit 10
fplbot players --position FWD --min-xp 4.0
```

## `fplbot gameweeks`

List the first 8 gameweeks with names, deadlines, and `current` / `next` status. Takes no options.

```bash
fplbot gameweeks
```

## `fplbot fixtures`

List the next 10 unfinished fixtures with home/away team IDs, kickoff, and difficulty ratings.

| Option | Default | Description |
|---|---|---|
| `--team` | none | Reserved team-name filter (currently not applied to the displayed rows) |

```bash
fplbot fixtures
```

## `fplbot transfers`

Recommend transfers across a horizon by comparing your squad with the multi-GW optimal trajectory.

| Option | Default | Description |
|---|---|---|
| `--horizon`, `-H` | `3` | Number of gameweeks |
| `--budget`, `-b` | `100.0` | Squad budget in £m |
| `--max-transfers`, `-m` | `2` | Max transfers per gameweek |
| `--use-ml` | off | Use ML xP predictions |

```bash
fplbot transfers --horizon 3 --max-transfers 2
```

> **Placeholder squad:** The FPL public API does not expose personal squads, so the CLI uses `players[:15]` as a demo squad. For your real team, call `fplbot.transfers.recommend_transfers(current_squad=...)` from Python with your `Player` objects.

## `fplbot draft`

Simulate a snake draft and recommend picks using value over replacement player (VORP), positional scarcity, and roster balance.

| Option | Default | Description |
|---|---|---|
| `--teams`, `-t` | `10` | Number of managers in the league |
| `--my-team`, `-m` | `1` | Your draft position (1 = first pick) |
| `--rounds`, `-r` | `15` | Number of rounds to simulate |
| `--use-ml` | off | Use ML xP predictions |

```bash
fplbot draft --teams 10 --my-team 3 --rounds 15
```

## `fplbot train-ml`

Train the three local scikit-learn models (xP, minutes category, price-change direction) and save them to `models/`.

| Option | Default | Description |
|---|---|---|
| `--model-dir`, `-d` | `models` | Output directory |
| `--format`, `-f` | `pkl` | `pkl` or `onnx` (ONNX requires `pip install -e ".[ml]"`) |

```bash
fplbot train-ml
fplbot train-ml --format onnx --model-dir models
```

## `fplbot ml-predict`

Show ML-predicted xP next to FPL `ep_next` and the difference.

| Option | Default | Description |
|---|---|---|
| `--min-xp` | `0.0` | Minimum ML xP |
| `--limit`, `-l` | `20` | Max rows to display |

```bash
fplbot ml-predict --min-xp 4.0 --limit 25
```

If models are missing, run `fplbot train-ml` first.

## Using the Python API directly

The CLI wraps the same functions you can import in a notebook or script:

```python
from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_players
from fplbot.optimize.single_period import solve_single_period
from fplbot.optimize.multi_gw import solve_multi_gameweek
from fplbot.transfers import recommend_transfers

players = fetch_players()
result = solve_single_period(budget=100.0, players=players, solver="cbc")
print(result.total_expected_points, [p.web_name for p in result.starting_11])

plan = solve_multi_gameweek(horizon=3, budget=100.0, players=players)
for gw in plan.horizon:
    print(gw.gameweek, gw.expected_points, gw.chip)
```

Pass `players` explicitly to avoid network calls in unit tests; see [Testing locally](testing.md).
