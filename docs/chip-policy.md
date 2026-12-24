# Chip Policy — Signal to Chip Mapping (Day 13)

**Source:** `fplbot/agent/chip_signals.py`  
**Related:** Chapter 13 of the 21-day plan; Day 14 chip timing evaluator

## Signal-to-chip mapping

Each chip has an ideal window and a set of data signals that make it
attractive. The signals are computed per gameweek by `chip_signals.py`;
this document states the policy that the Day 14 evaluator implements.

| Chip | Effect | Ideal window | Primary signals |
|---|---|---|---|
| **Wildcard (WC)** | Unlimited transfers for one gameweek without points hits; squad reset persists | When the squad is decayed and a friendly fixture run follows | Low squad_health, price drift since buy, favourable next-4 FDR map |
| **Free Hit (FH)** | One-gameweek optimal 15 from all players; reverts afterwards | A blank gameweek, or a chaotic week with rotation risk | is_blank true; wide availability problems across the squad |
| **Bench Boost (BC)** | All four bench players score that gameweek | A double gameweek with a deep bench | is_double true AND bench_strength high |
| **Triple Captain (TC)** | Captain scores triple instead of double | A double gameweek with an elite captain option | is_double true AND captain_ceiling high |

## Policy rules (implemented in Day 14)

1. **Free Hit:** Consider only when `is_blank` is true for the gameweek, or
   when squad_health is low and many players carry injury/doubt news.
   Rationale: FH burns the squad for one gameweek, so it's only worth it
   when a large chunk of the squad can't score anyway.

2. **Bench Boost:** Consider only when `is_double` is true AND
   `bench_strength` is high (the best 4 bench players have meaningful
   predicted points). Rationale: BC is worthless on a blank and weak on a
   single gameweek with a thin bench.

3. **Triple Captain:** Consider only when `is_double` is true AND
   `captain_ceiling` is high (an elite captain option). Rationale: TC
   multiplies one player's points; it needs both a double gameweek (more
   minutes/opportunity) and a ceiling player.

4. **Wildcard:** Consider when `squad_health` is low (decayed/injured
   squad) AND a friendly fixture run follows (next 4 GWs have low avg FDR).
   Rationale: WC resets the squad; it's best spent before a run of easy
   fixtures so the new squad compounds.

## Signal thresholds (tunable)

These are starting values, held so they can be adjusted without code changes
in a future config file:

- `bench_strength` high: >= 16 predicted points across the best 4 bench players
- `captain_ceiling` high: >= 6.0 predicted points
- `squad_health` low: < 0.6 (more than ~40% of the squad injured/form-decayed)
- `is_double` / `is_blank`: boolean from the FixtureMatrix

## Honesty about model quality

Predicted points (ep_next / form) are estimates. The chip engine treats them
as **ordinal signals** (better vs. worse weeks) rather than precise point
totals. When no double gameweek is visible within the horizon, the correct
output is **hold** — spending a single-use chip on a mediocre week forecloses
a stronger window later, and that option value is stated explicitly.
