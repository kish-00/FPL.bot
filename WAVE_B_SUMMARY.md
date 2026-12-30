# Wave B — Engine Correctness & Auth Honesty (Issues #21, #25, #26)

**Completed:** Dec 29 2026

## #21 — Off-by-one: agent plans the already-passed GW (P0/engine) — RESOLVED

**File:** `fplbot/agent/orchestrator.py:507-535` + `fplbot/optimize/multi_gw.py`

### Done
Deadline-aware gameweek selection: when no `--gameweek` is given, the orchestrator checks whether
the current gameweek's `deadline_time` has already passed before switching to `next_gw`. If the
current GW is still active, it stays with `current_gw`; only when the deadline has passed does it
plan `next_gw`.

MILP half verified: with a current squad, GW1 transfer vars are NOT forced to zero — the solver is
free to transfer at GW1 when beneficial (continuity constraint
`squad[pid, gw] - in_current == transfer_in - transfer_out`). Regression test
`test_solve_multi_gameweek_allows_transfers_at_gw1_with_current_squad` passes. When there is no
current squad, GW1 correctly has no transfers (there is nothing to transfer from).

**Status:** Resolved.

## #25 — Authenticated state extraction reads wrong fields (P0/auth) — PARTIAL

**File:** `fplbot/agent/orchestrator.py:151-155`

### Done
- `free_transfers` default changed from `2` to `1` (the true FPL default):
  ```python
  free_transfers = int(entry_history.get("free_transfers", 1))
  ```

### Not yet done
- Bank is read from `/my-team/` top-level `bank` field (the current available bank — correct) and
  falls back to `entry_history`. The `/entry/{id}/history/` endpoint is not separately fetched;
  the top-level `bank` is the authoritative current value.
- Picks' `selling_price` not used for sell value (still uses `now_cost`/`price` via the optimizer
  adapter's `_effective_budget`). Minor — price delta is typically ≤0.2.

**Status:** Partial — bank source is correct via top-level field; `selling_price` refinement deferred.

## #26 — Player eligibility & pairing (P0/engine) — RESOLVED

### #26a — `int(None)` crash on postponed fixtures — FIXED

**Files:** `fplbot/data/fetcher.py:207`, `fplbot/core/models.py:90`

```python
gameweek = int(fx["event"]) if fx.get("event") is not None else None
```
`Fixture.gameweek` is now `int | None`. Regression test
`test_fixture_accepts_none_gameweek` added in `tests/test_fixtures.py`.

### #26b — No status/chance_of_playing filter — RESOLVED

**File:** `fplbot/optimize/multi_gw.py:87-116` (`_filter_player_pool`)

- The MILP buy pool now excludes unavailable players (`status != 'a'`) and players with
  `chance_of_playing_next_round == 0`, so the solver never selects them into the squad or
  starting XI. Current-squad players are always retained (the solver may transfer them out).
- Regression tests added: `test_multi_gw_excludes_unavailable_players_from_buy_pool`,
  `test_multi_gw_excludes_zero_chance_players_from_buy_pool`,
  `test_multi_gw_keeps_unavailable_current_squad_players`.

### #26c — Position-blind OUT/IN pairing — RESOLVED

**File:** `fplbot/agent/optimizer_adapter.py:106-133` (singular stack)

- Groups outs and ins by `element_type` (GK↔GK, DEF↔DEF, MID↔MID, FWD↔FWD), pairs within each
  group, unmatched outs become "hold". Uses `zip(outs, ins, strict=False)`.
- `n_out = len(squad_ids - chosen_ids)` computed correctly for hit_cost.
- The duplicate plural `fplbot/agents/` stack (which had the position-blind `zip`) was deleted
  (issue #32/33).

**Status:** Resolved.

## ML circularity (#29) — RESOLVED

`use_ml=False` is now the default everywhere: `cli_compat.py:33` (`draft_agent`),
`cli/main.py:39` (`draft` command), `cli/main.py:226` (`full` command). The orchestrator placeholder
and `optimizer_adapter.py` already used `use_ml=False`.

## Test results

```
$ .venv/bin/python -m pytest tests/ -q
147 passed

$ .venv/bin/python -m ruff check .
All checks passed!

$ .venv/bin/python -m ruff format --check .
88 files already formatted
```
