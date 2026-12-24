# FPL.bot — Transfer Agent Logic Design (Day 9, Paper Day)

**Status:** Design (paper) — to be implemented Day 10 (`fplbot/agents/transfer_agent.py`)  
**Weights:** `fplbot/config/transfer_weights.yaml`  
**Related:** Chapter 11 of the 21-day plan; ADR-002 (optimizer adapter); Day 5 fixture matrix

## 1. Design goal

Score every player in the squad (sell side) and every available player on the market (buy side) with a small set of **interpretable features**, hold every weight in YAML, and attach a **rationale sentence** to every recommendation. The pair of shortlists then meets the optimizer adapter (Day 7), which decides the best concrete combination — including hold.

## 2. Features, sources, and roles

| Feature | Source | Used in | Role |
|---|---|---|---|
| **Form index** | element-summary histories (points, minutes, involvement over last 3-5 GWs) | Sell + buy | Core signal — weighted recent points/minutes |
| **Fixture outlook** | Day 5 difficulty matrix, next 2-3 GWs, inverted FDR | Sell + buy | Separates form from opportunity; easy runs score high |
| **Availability** | bootstrap-static `chance_of_playing` + `news` flags | Sell + buy | Demotes injury risks fast |
| **Minutes security** | history + team context (starts vs sub appearances) | Buy | Rewards players who finish matches |
| **Price & bank fit** | bootstrap-static + my-team | Buy | Filters unaffordable candidates before the solver |
| **ML expected points** | existing scikit-learn xP models | Optional blend | Small fixed weight; documented, never decisive alone |

## 3. Scoring formulas

### 3.1 Normalization

All features are normalized to 0..1 before weighting so weights are comparable:

- `form_norm(p)` = form of `p` divided by the max form in the relevant pool (squad for sells, market for buys).
- `fixture_norm(p)` = average FDR over the next 2-3 GWs, mapped so easiest = 1.0, hardest = 0.0: `1 - (avg_fdr - 1) / 4`.
- `availability_norm(p)` = `chance_of_playing / 100`, demoted to 0.0 if `news` contains injury/doubt keywords.
- `minutes_norm(p)` = minutes played / minutes available over the last 5 GWs.
- `value_norm(p)` = form / price, normalized within pool.

### 3.2 Sell score (higher = more likely to transfer OUT)

```
sell_score[p] =
  0.40 * (1 - form_norm(p))               # poor form
+ 0.25 * (1 - fixture_norm(p))            # hard upcoming run
+ 0.20 * (1 - availability_norm(p))       # injury/availability risk
+ 0.15 * (1 - minutes_norm(p))            # minutes threat
```

Weights live in `fplbot/config/transfer_weights.yaml` under `sell.*`. A sell candidate is any squad player whose sell score exceeds a configurable threshold and for which a better, affordable replacement exists in the buy pool.

### 3.3 Buy score (higher = more likely to transfer IN)

```
buy_score[c] =
  0.35 * form_norm(c)
+ 0.25 * fixture_norm(c)
+ 0.20 * minutes_norm(c)
+ 0.15 * value_norm(c)
+ 0.05 * ml_blend(c)                      # optional xP blend
```

Weights live under `buy.*` in the YAML. Candidates are pre-filtered by price: `price <= bank + sale_value_of_outgoing`.

## 4. Rationale template

Every recommendation carries a fixed-template sentence so output reads consistently and is auditable:

```
OUT - {out_player}, form {out_form:.1f} ppg, upcoming FDR {out_fdr:.1f}/5,
      {out_news};
IN  - {in_player}, form {in_form:.1f} ppg, upcoming FDR {in_fdr:.1f}/5;
      cost £{cost_delta:+.1f}m{frag_hit}
```

- `{out_news}` = the player's news string, or "fit" when clear.
- `{frag_hit}` = `, -4pt hit` when the transfer exceeds free transfers, else empty.

## 5. Hit economics (Day 11 contract)

A `-4` point hit is recommended only when the expected gain over the next 2 gameweeks clears `hit.gain_threshold` (default 3.0 EP). Otherwise the agent outputs **HOLD** — a first-class outcome, stated without apology.

## 6. Worked example (hand-checked)

**Scenario:** Squad contains mid-price midfielder "Saka" (£8.4m) and the market contains in-form forward "Haaland" (£15.9m). Bank = £2.0m, free transfers = 2.

**Step 1 — Sell score for Saka:**
- form 2.1 ppg; squad max form 4.4 → `form_norm` = 0.48 → `(1 - 0.48)` = 0.52
- upcoming FDR avg 4.2 over next 3 GWs → `fixture_norm` = `1 - (4.2-1)/4` = 0.20 → `(1 - 0.20)` = 0.80
- chance_of_playing 100, no news → `availability_norm` = 1.0 → `(1 - 1.0)` = 0.0
- minutes 90/90 over 5 GWs → `minutes_norm` = 1.0 → `(1 - 1.0)` = 0.0

```
sell_score = 0.40*0.52 + 0.25*0.80 + 0.20*0.0 + 0.15*0.0
           = 0.208 + 0.20 + 0.0 + 0.0
           = 0.408
```

**Step 2 — Buy score for Haaland:**
- form 6.8 ppg; market max 6.8 → `form_norm` = 1.0
- upcoming FDR avg 2.1 → `fixture_norm` = `1 - (2.1-1)/4` = 0.725
- minutes_norm = 0.95; value_norm = 0.30 (normalized); ml_blend = 0.60

```
buy_score = 0.35*1.0 + 0.25*0.725 + 0.20*0.95 + 0.15*0.30 + 0.05*0.60
          = 0.35 + 0.181 + 0.19 + 0.045 + 0.03
          = 0.796
```

**Step 3 — Decision:** Buy score 0.796 clearly exceeds sell score 0.408; cost delta = £15.9 - £8.4 = +£7.5m > bank £2.0m, so unaffordable → Saka stays, HOLD. If Haaland were £9.5m (delta +£1.1m ≤ bank), the pair goes to the optimizer adapter, which confirms or rejects the swap within formation and team-cap constraints.

**Rationale string produced:**
```
OUT - Saka, form 2.1 ppg, upcoming FDR 4.2/5, fit;
IN  - Haaland, form 6.8 ppg, upcoming FDR 2.1/5;
      cost £+7.5m (unaffordable with £2.0m bank) → HOLD
```

## 7. Acceptance (Day 9)

- `docs/agent-logic.md` committed with formulas, weights, rationale template, worked example (this document).
- Weights committed to `fplbot/config/transfer_weights.yaml`.
- No code changes required on Day 9; implementation follows Day 10.
