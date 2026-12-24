# FPL.bot — Agent Specification (one-page)

**Project:** FPL.bot — autonomous Fantasy Premier League agent  
**Challenge:** Open Agentic Web Challenge (Cognizant · Devpost)  
**Date:** Thu Dec 24, 2026 (Day 1)  
**Status:** Draft v1.0

## Mission

Turn FPL.bot from a Fantasy Premier League optimization suite into a browser-native autonomous agent: a manager agent that observes the live game state, decides transfers, captaincy and chip timing, explains its reasoning, runs on a schedule, and exposes itself to users and other agents through a public agentic website.

## Inputs (observed each run)

| Input | Source | Auth |
|---|---|---|
| Player pool (price, form, news, chance_of_playing, ep_next) | `/bootstrap-static/` | Public |
| Teams and strength ratings | `/bootstrap-static/` | Public |
| Fixtures + difficulty (FDR 1-5) | `/fixtures/` | Public |
| Gameweek list with deadlines | `/bootstrap-static/` events | Public |
| Current squad, bank, free transfers, chip state | `/my-team/{entry_id}/` | Login session (Playwright storage_state) |
| Chips used this season | `/entry/{entry_id}/history/` | Public |
| Entry validation | `/entry/{entry_id}/` | Public |

## Outputs (produced each run)

- `plan.json` — machine-readable weekly plan (transfers, captain, chip, rationales, inputs digest)
- `plan.md` — human-readable weekly plan a manager can act on top to bottom
- `journal.md` / `state/last_run.json` — structured decision journal for audit and idempotency
- Public site: latest plan served via Cloudflare Worker; `agent-network.json` descriptor

## Boundaries (recommend-first)

1. **Default dry-run:** every run computes and explains a plan without touching the FPL account.
2. **No silent writes:** saving transfers or playing a chip requires explicit confirm mode; even then the plan recommends manual review first.
3. **Session hygiene:** the authenticated session lives only in a gitignored local file (`storage_state.json`); never committed.
4. **Courtesy:** cache-first reads, at least one second between remote calls, no parallel hammering of the FPL API.
5. **No silent guesses:** on schema drift, 5xx, or empty responses the run logs and skips — never invents data.

## Agent network (declared in `agent-network.json`)

- **Manager agent:** owns the weekly observe → orient → decide → act → journal loop; delegates to specialists.
- **Data agent:** fetch, cache, validate FPL API responses.
- **Strategy agent:** transfer scoring, captaincy scoring, chip signal detection.
- **Optimization agent:** wraps the existing CBC MILP solver via an adapter (solver code untouched).
- **Publisher agent:** writes plan.json/plan.md, pushes latest plan to the public site.

## Success looks like

One command (`fplbot agent plan`) goes from live FPL data to a complete, reasoned weekly plan; a second command runs it on a schedule; a public URL lets anyone — or another agent — read the latest plan and the agent-network descriptor.
