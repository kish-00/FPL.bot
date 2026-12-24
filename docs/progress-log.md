# FPL.bot — Development Progress Log

**Project:** Open Agentic Web Challenge entry  
**Branch:** feature/agentic-web-challenge  
**Format:** one entry per build day; API quirks recorded here prevent repeat surprises.

---

## Day 1 · Thu Dec 24 — Scope, Environment and First Data

- `docs/challenge-checklist.md`: Devpost submission requirements mapped to build days; milestone gates M1/M2/M3 defined.
- `docs/agent-spec.md`: one-page agent spec (inputs, outputs, recommend-first boundaries, agent network).
- `scripts/pw_smoke.py`: headless Playwright smoke test — page title asserted, `bootstrap-static` via request context returns HTTP 200, screenshot saved.
- Verified live: 686 players, 20 teams, GW17 next, deadline 2026-12-26T11:00Z.
- Playwright + Chromium installed in `.venv` (gitignored). `storage_state.json` added to `.gitignore`.
- **Commit:** b7bbe5a

## Day 2 · Fri Dec 25 — API Map and Data Contracts

- `docs/api-map.md`: full endpoint map (bootstrap-static, fixtures, event live, event-status, element-summary, entry/history/picks/transfers, my-team, writes) with auth column, fields that matter, per-endpoint TTL. `/my-team/{entry_id}/` is the single authenticated read.
- `fplbot/data/cache.py`: `CacheManager` — disk cache under `data/cache/`, per-endpoint TTL, atomic writes, offline `get_offline()`.
- `tests/test_cache.py`: 7 offline tests, all green.
- **Commit:** 0ed85a7

## Day 3 · Sat Dec 26 — Playwright Fundamentals I: Navigation and Extraction

- `scripts/pw_fundamentals.py`: six browser commands demonstrated — goto/title/screenshot on FPL site, locator/text_content on a controlled static page, API request context fetches bootstrap-static (HTTP 200, 686 players / 20 teams).
- Confirmed API-first rule: DOM heading extraction on FPL is best-effort (class names change), falls back gracefully to the API.
- **Commit:** 83bd56a (with Day 4)

## Day 4 · Sun Dec 27 — Playwright Fundamentals II: Authenticated Session Persistence

- `fplbot/agent/session_manager.py`: `SessionManager` — capture login once (headed, polls `/my-team/` until validated), persist to gitignored `data/storage_state.json`, reuse headlessly, validate via status codes (200/401/403).
- `tests/test_session_manager.py`: 7 offline tests (mocked context), all green.
- `scripts/pw_fundamentals.py`: moved here from Day 3; combined fundamentals script.
- **Commit:** 83bd56a

## Day 5 · Mon Dec 28 — Fixture Difficulty Matrix, Blanks and Doubles

- `fplbot/agent/fixtures.py`: `FixtureMatrix` — team-by-gameweek FDR grid (`difficulty`, `difficulty_window`), `doubles()`, `blanks()`, `has_double/has_blank`.
- `tests/test_fixtures.py`: 7 offline tests on synthetic snapshot (double GW, blank GW), all green.
- **Commit:** cef76e3

## Day 6 · Tue Dec 29 — Browser Strategy Decision (ADR-001) + Observe Step

- `docs/adr/001-browser-strategy.md`: Playwright chosen over Selenium (storage_state + API request context); API-first navigation policy.
- `scripts/observe_step.py`: observe step — refresh cache, build difficulty matrix, squad-state view (GW16 current, GW17 next, deadline 2026-12-26T11:00Z), double/blank signals, explicit list of what's missing without `/my-team/` auth.
- **Commit:** 1cb3492

## Day 7 · Wed Dec 30 — Optimizer Adapter Contract (ADR-002)

- `docs/adr/002-optimizer-integration.md`: adapter contract, division of labour (agent narrows, solver decides), data-flow diagram.
- `fplbot/agent/optimizer_adapter.py`: `SquadView`/`Candidates`/`Transfer`/`Plan` dataclasses + `solve_week()` — thin wrapper around `solve_single_period` (unchanged). Sales fund purchases; `hit_cost = max(0, transfers − free_transfers) × 4`. Offline when a player pool is passed.
- `tests/test_optimizer_adapter.py`: 6 offline tests (valid 15-man squad, formation/team-cap, budget, hit cost, hold), all green.
- **Commit:** fd07a7a

## Day 8 · Thu Dec 31 — Phase 1 Checkpoint: Dry-Run Pipeline (Milestone M1)

- `fplbot/agent/pipeline_demo.py`: one command — live FPL API → fixture-difficulty matrix → optimizer adapter → squad/bench/cost/transfers/hit cost. Verified end to end with live data (GW17).
- Tagged `milestone-m1`.
- **API quirks logged:**
  - `players[:15]` from bootstrap are all Arsenal (team 1) — not a valid placeholder squad under max-3-per-team; buy pool must be team-diverse (top ep_next across all teams).
  - CBC solver prints a verbose solver log to stdout; tolerable for a demo, consider silencing for production runs.
  - `fetch_players()` goes via Cloudflare Worker with direct-API fallback; both work.
- **M1 exit criterion met:** one command reproduces live-API → optimal squad via the adapter on a fresh checkout.
- **Commit:** (this session)

---

## Milestone gates

| Milestone | Session | Status | Exit criterion |
|---|---|---|---|
| M1 — Dry-run pipeline | Day 8 (Thu Dec 31) | ✅ Done | One command: live FPL API → optimal squad via adapter |
| M2 — Orchestrator v1 | Day 15 (Tue Jan 5) | ⬜ | One command → complete weekly plan with rationales |
| M3 — Ship and submit | Day 21 (Sun Jan 10) | ⬜ | Public site live, video recorded, Devpost draft complete, release tagged |
