# Decision Interpretation Guide — Reading `plan.md`

This guide explains how to read the agent's weekly plan output (`plan.md`) and
what each recommendation means for your FML team.

## Plan sections

### Gameweek
The target gameweek for this plan. The agent plans the next open gameweek — if
the current gameweek's deadline has passed, it switches to the next one.

### Deadline
The transfer deadline for the target gameweek (UTC). Transfers must be made
before this time to take effect.

### Session
Whether an authenticated FPL session was available:
- `public-only` — no login session; plan uses the real squad from the public
  `/api/entry/{id}` endpoint (via `fplbot agent plan --entry-id`), so
  recommendations are personalised to your team without authentication.
- `authenticated` — legacy mode; squad from `/my-team/` (no longer used by the agent).

### Chip
The recommended chip (Wildcard / Free Hit / Bench Boost / Triple Captain) or
`hold`. Each recommendation includes a `why` rationale and expected uplift.

### Transfers
Recommended player swaps (OUT → IN). Each transfer includes:
- **Cost delta:** price difference (positive = spending, negative = saving)
- **Hit cost:** -4 points per transfer beyond your free allowance
- **Expected gain:** predicted points improvement over 2 gameweeks

The agent only recommends a transfer if it's forced (injured starter) or the
expected gain clears the configured threshold (default 3.0 EP).

### Captain
The recommended captain for the gameweek, with a score and rationale based on
form × fixture difficulty × opposition strength.

## How to use the plan

1. **Review the rationale** — each recommendation includes a plain-language
   explanation. Don't follow blindly; check the players' news and form.
2. **Check your free transfers** — transfers within your free allowance cost
   0 points. Transfers beyond that cost -4 points each.
3. **Verify the deadline** — make changes before the gameweek deadline.
4. **Consider the chip** — if the agent recommends a chip, assess whether the
   gameweek context (blank/double) matches your squad situation.

## Example

```
# FPL.bot Weekly Plan — Gameweek 18
Generated: 2026-12-29T08:21:07Z | Deadline: 2026-12-29T18:00:00Z
Authenticated session: no (public data only)

## Summary
1 transfer(s); forced: starter unavailable | Manzambi: form 0.94 x fixture 0.60 x opposition 1.00 = 0.56 | hold: no chip improves expected value

## Transfers
- OUT Digne -> IN F.Kadıoğlu (£-0.2)
- Hit cost: 0 pts
- Expected gain (2 GWs): 10.6 EP

## Captain
- Manzambi (score 0.5641)
```

This plan recommends one forced transfer (Digne is unavailable), saving £0.2m
with no hit cost, and captaining Manzambi based on his form, fixture, and
opposition. No chip is recommended because none improves expected value enough
to justify spending it.
