# ADR-002 — Optimizer Integration via Adapter

**Date:** Wed Dec 30, 2026 (Day 7)  
**Status:** Accepted  
**Owners:** FPL.bot agent workstream

## Context

FPL.bot already ships a CBC-backed mixed-integer linear program
(`fplbot.optimize.single_period.solve_single_period`) that picks an optimal
15-man squad. The agent must use this solver without rewriting it — the
solver's mathematical correctness is a key judging story, and agent code must
never introduce a solver bug.

## Decision

Integrate through an **adapter**: a thin, pure-function wrapper
(`fplbot.agent.optimizer_adapter`) that translates the agent's world view into
the solver's inputs and the solver's answer back into the agent's terms. The
adapter only builds inputs and reads outputs — `solve_single_period` is called
as-is and is never edited.

## Adapter contract

| Direction | Field | Meaning |
|---|---|---|
| Input | squad (15 players with sell prices) | Current squad, read from the public `/api/entry/{id}` Worker proxy |
| Input | bank | Cash available in the team (£m) |
| Input | free_transfers | Transfers available before a points hit applies |
| Input | buy_candidates / sell_candidates | Agent shortlisted player pools with prices |
| Input | price_map | Current now_cost for every candidate |
| Output | squad_15 | The optimal squad for the gameweek |
| Output | transfers | Concrete moves with in/out players and prices |
| Output | hit_cost | Points spent on extra transfers (−4 each) |
| Output | objective | The solver's predicted value of the plan |

## Division of labour

- **The agent narrows:** transfer agent nominates buy/sell shortlists; captain
  and chip agents set context.
- **The solver decides:** the MILP returns the provably optimal combination
  within that universe — including the possibility of no change.

The adapter's player pool = current squad + buy candidates; effective budget
= bank + sell value of the current squad (so sales fund purchases, exactly as
real transfers work). Transfers out = current squad players absent from the
result; transfers in = result players absent from the current squad;
`hit_cost = max(0, transfers_out − free_transfers) × 4`.

## Data flow (text diagram)

```
cache (bootstrap/fixtures) 
    │
    ▼
agent builds view: squad, bank, free_transfers, price_map
    │
    ▼
transfer agent → buy_candidates, sell_candidates  (narrows)
    │
    ▼
optimizer_adapter.solve_week(view, candidates)
    │  maps to solve_single_period(players=pool, budget=effective_budget)
    ▼
CBC MILP (solve_single_period — UNCHANGED)
    │
    ▼
adapter reads OptimizationResult → squad_15, transfers, hit_cost, objective
    │
    ▼
orchestrator emits plan.json / plan.md
```

## Consequences

- **Positive:** solver is authoritative and untouched; solver bugs cannot be
  introduced by agent code; adapter is a pure function → easily unit-tested
  with frozen snapshots, no network.
- **Negative:** `solve_single_period` has no "forced-in" or "forced-out"
  player constraints, so the adapter cannot strictly enforce that only
  `sell_candidates` are dropped. Mitigation: the transfer agent's shortlists
  guide the solver, and the adapter reports actual transfers so the agent can
  validate them against the shortlist. Full sell-pool enforcement can be
  added later by extending the solver or pre-filtering the pool.

## Related

- Day 7: `fplbot/agent/optimizer_adapter.py` + unit test
- Chapter 10 of the 21-day plan: full adapter contract
