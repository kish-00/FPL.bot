# CLI Reference

All commands are exposed through the `fplbot` entry point (Typer + Rich). Run
`fplbot --help` or `fplbot <command> --help` for the always-current list of
flags.

## Top-level commands

### `fplbot draft`

Build an optimal draft squad using the agent.

| Option | Default | Description |
|---|---|---|
| `--budget`, `-b` | `100.0` | Squad budget in £ millions |
| `--use-ml` | `true` | Use ML predictions instead of FPL `ep_next` |
| `--gameweek` | none | Target gameweek |

```bash
fplbot draft --budget 100
fplbot draft --budget 100 --gameweek 17
```

### `fplbot transfers`

Recommend transfers for a gameweek.

| Option | Default | Description |
|---|---|---|
| `gameweek` (arg) | — | Target gameweek number |
| `--max-transfers`, `-m` | `2` | Maximum transfers to recommend |

```bash
fplbot transfers 17
fplbot transfers 17 --max-transfers 1
```

### `fplbot chips`

Optimize chip timing across the season. Takes no options.

```bash
fplbot chips
```

### `fplbot captain`

Recommend a captain (and vice-captain) for a gameweek.

| Option | Default | Description |
|---|---|---|
| `gameweek` (arg) | — | Target gameweek number |

```bash
fplbot captain 17
```

### `fplbot full`

Run the full end-to-end agent workflow (draft + transfers + chips + captain).

| Option | Default | Description |
|---|---|---|
| `gameweek` (arg) | — | Target gameweek number |
| `--budget`, `-b` | `100.0` | Squad budget |

```bash
fplbot full 17 --budget 100
```

## Agent commands (`fplbot agent`)

The agent commands run the observe → orient → decide → act → journal loop and
publish to the public Worker. The agent is **recommend-first** by default
(dry-run): it computes and explains a plan without publishing. Use `--confirm`
to publish to the Worker.

### `fplbot agent plan`

Run the agent loop and publish the plan to the public Worker.

| Option | Default | Description |
|---|---|---|
| `--entry-id` | none | FPL entry id (squad read from public `/api/entry/{id}`) |
| `--gameweek` | none | Target gameweek |
| `--confirm` | off | Enable write/publish to the Worker |
| `--allow-placeholder` | off | Keep going when the real squad could not be read |

```bash
fplbot agent plan --gameweek 17        # dry-run: compute only
fplbot agent plan --gameweek 17 --confirm  # publish to /api/plan
```

If the real squad cannot be read (bad entry ID, no picks yet, bank
unavailable), the plan is computed from a **placeholder squad**. The command
prints a "Not a personal plan" panel with the exact reason and exits `1`.
Pass `--allow-placeholder` to continue anyway; publishing a placeholder plan
is always refused.

### `fplbot agent run`

Deprecated — the `/api/run` endpoint was removed from the Worker. Use
`fplbot agent plan --gameweek <GW> --entry-id <ID> --confirm` instead to
compute and publish a plan.

| Option | Default | Description |
|---|---|---|
| `--entry-id` | none | FPL entry id |

```bash
fplbot agent run --entry-id 123456   # exits 1: use `fplbot agent plan` instead
```

### `fplbot agent status`

Read the latest published plan and Worker health. Takes no options.

```bash
fplbot agent status
```

## Authentication

The write endpoint (`POST /api/plan`) is optionally protected by a shared
secret. Set the `FPLBOT_API_TOKEN` environment variable (and configure it as a
Worker secret via `wrangler secret put FPLBOT_API_TOKEN`) to require
`Authorization: Bearer <token>` on write requests. The CLI sends this header
automatically when the variable is set.

## Using the Python API directly

The CLI wraps functions you can import in a notebook or script:

```python
from fplbot.core.models import Player
from fplbot.data.fetcher import fetch_players

players = fetch_players()  # list[Player], live FPL data
```

Pass `players` explicitly to avoid network calls in unit tests; see
[Testing locally](testing.md).
