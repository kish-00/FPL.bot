# FPL API Data Map and Contracts

**Source:** https://fantasy.premierleague.com/api (public, no key required for reads)  
**Verified:** Day 2, Fri Dec 25, 2026 — live responses against bootstrap-static (686 players, 20 teams, GW17 next, deadline 2026-12-26T11:00Z)  
**Auth rule:** Only `/my-team/{entry_id}/` and write endpoints require the logged-in Playwright session; everything else is public.

## Endpoint map

| Endpoint | Returns | Auth | Agent use | TTL | Cache key |
|---|---|---|---|---|---|
| `GET /bootstrap-static/` | All players (`now_cost`, `status`, `news`, `chance_of_playing`), teams (strength ratings), gameweeks with deadlines, element types | Public | Player pool, prices, availability, deadline awareness | 6 h | `bootstrap-static` |
| `GET /fixtures/` (optional `?event={gw}`) | Every fixture: teams, kickoff, home/away, difficulty 1–5 | Public | Difficulty matrix, blank and double gameweek detection | 6 h | `fixtures` |
| `GET /event/{gw}/live/` | Live and final points and stats for every player in a gameweek | Public | Bonus-point monitoring, post-gameweek review | 1 min (while matches live) | `event-{gw}-live` |
| `GET /event-status/` | Whether a gameweek's data has been fully processed | Public | Know when results are final before journaling outcomes | 15 min | `event-status` |
| `GET /element-summary/{player_id}/` | A player's gameweek-by-gameweek history and upcoming fixtures | Public | Form features for transfer and captain scoring | 1 h | `element-summary-{player_id}` |
| `GET /entry/{entry_id}/` | Manager profile for a team id | Public | Validate the configured entry id | 6 h | `entry-{entry_id}` |
| `GET /entry/{entry_id}/history/` | Season and gameweek history including chips used | Public | Which chips remain for the chip engine | 6 h | `entry-{entry_id}-history` |
| `GET /entry/{entry_id}/event/{gw}/picks/` | The 15-man lineup for a past gameweek | Public | Historical analysis and journal validation | 6 h | `entry-{entry_id}-picks-{gw}` |
| `GET /entry/{entry_id}/transfers/` | Transfer log with costs | Public | Cross-check executed transfers against the plan | 6 h | `entry-{entry_id}-transfers` |
| `GET /my-team/{entry_id}/` | Current squad with purchase/selling prices, bank, free transfers, chip state | Login session | **The agent's eyes on its own team** (squad state, bank, chips) | 15 min | `my-team-{entry_id}` |
| Write endpoints (lineup, transfers, chips) | Authenticated mutations of the team | Login session | Deferred in v1: recommend-only | — | — |

## Fields that matter (read by the agent)

| Field | Endpoint | Used by |
|---|---|---|
| `now_cost` | bootstrap-static | Transfer buy/sell pricing, optimizer budget |
| `chance_of_playing_next_round` / `chance_of_playing_this_round` | bootstrap-static | Availability filter (demote injury risks) |
| `news` / `news_dt` | bootstrap-static | Availability + rationale strings |
| `status` (`a`/`d`/`n`/`u`) | bootstrap-static | Availability (`is_available`) |
| `element_type` / position | bootstrap-static | Position constraints in optimizer |
| `team_id` / `team_name` | bootstrap-static | Team caps (max 3 per club), fixture lookup |
| `form`, `ep_next`, `points_per_game` | bootstrap-static | Transfer scoring, captain form index |
| `selected_by_percent` | bootstrap-static | Captain differential / ownership factor |
| `minutes`, `goals_scored`, `assists` | bootstrap-static + element-summary | Form index, minutes security |
| `difficulty_h` / `difficulty_a` | fixtures | FDR matrix (1 = easiest, 5 = hardest) |
| `event` (gameweek) | fixtures | Gameweek grouping for matrix |
| `kickoff_time` | fixtures | Gameweek window boundaries |
| `deadline_time` | bootstrap-static (events) | Deadline countdown, scheduling |
| `is_current` / `is_next` / `is_previous` | bootstrap-static (events) | Current gameweek state |
| `chips` (played list) | entry history | Which chips remain available |
| Squad, bank, `free_transfers`, chip state | my-team (authenticated) | Orient step — what the manager actually has |

## Authentication decision (Day 2 outcome)

- **Public reads:** bootstrap-static, fixtures, event live, event-status, element-summary, entry/history/picks/transfers — fetched via plain HTTP (or Playwright request context), no login needed.
- **Authenticated read:** `/my-team/{entry_id}/` — requires the Playwright `storage_state` session captured on Day 4. Isolated in `agent/session_manager.py` so the rest of the pipeline stays public-data-only if login is unavailable.
- **Writes:** deferred in v1 (recommend-first); revisit platform terms before enabling.

## Cache contract

The cache module (`fplbot/data/cache.py`) stores each endpoint's raw JSON to disk under `data/cache/` keyed by a safe filename derived from the endpoint, with a TTL per endpoint type (see table). On a cache hit within TTL it returns the parsed JSON; on a miss or expiry it refetches. When offline, `get_offline()` returns the last cached value regardless of age so the pipeline can run end-to-end without the network — the property Chapter 16's offline tests rely on.
