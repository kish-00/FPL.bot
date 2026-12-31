# FPL.bot — Open Agentic Web Challenge Entry

**Challenge:** Open Agentic Web Challenge (Cognizant · Devpost)  
**Deadline:** Monday, January 11, 2027 · 16:00 UTC (08:00 Pacific)  
**Project:** FPL.bot — Autonomous Fantasy Premier League Agent  
**Repository:** https://github.com/kish-00/FPL.bot  
**License:** Apache-2.0

---


| Service | URL | Status |
|---|---|---|
| **Agent Site** | https://fplbot-dashboard.fpl-bot.workers.dev/agent | ✅ Live |
| **Agent Descriptor** | https://fplbot-dashboard.fpl-bot.workers.dev/agent-network.json | ✅ Live |
| **Worker API** | https://fplbot-data-pipeline.fpl-bot.workers.dev | ✅ Live |
| **Worker Health** | https://fplbot-data-pipeline.fpl-bot.workers.dev/api/health | ✅ Live |


## 🎯 Project summary

FPL.bot turns a Fantasy Premier League optimization suite into a
**browser-native autonomous agent** for the Open Agentic Web Challenge. Rather
than a script that crunches numbers, FPL.bot becomes an **agent network that
agentifies the Fantasy Premier League website**: a manager agent coordinates
specialist agents for data, transfers, captaincy and chips, declared in a
public agent-network descriptor, runnable and observable in the browser, and
callable by (and useful to) other agents.

## What the agent does

Each gameweek the agent runs an **observe → orient → decide → act → journal**
loop:

| Step | What happens |
|---|---|
| **Observe** | Refreshes the FPL API cache (players, fixtures, element summaries) and validates schemas |
| **Orient** | Establishes gameweek state: deadline countdown, free transfers, chips remaining (from the user's real squad — the authenticated /my-team/ session when a login was captured, otherwise the public /api/entry/{id} picks endpoint) |
| **Decide** | Chip timing → transfer recommendations → captaincy, each with rationale strings |
| **Act** | Writes `plan.json` / `plan.md`; publishes the latest plan to the public Worker; appends a decision-journal entry |
| **Journal** | Structured audit trail so runs are reproducible and idempotent |

The agent is **recommend-first**: it computes and explains a plan without touching
your FPL account. Write actions (saving transfers, playing a chip) require
explicit confirmation (`--confirm`), and even then the agent recommends manual
review first.

## Agent network (declared in `agent-network.json`)

- **Manager agent:** owns the weekly loop; delegates to specialists
- **Data agent:** fetch, cache, validate FPL API responses
- **Strategy agent:** transfer scoring, captaincy scoring, chip signal detection
- **Optimization agent:** wraps the existing CBC MILP solver through an adapter (solver code untouched)
- **Publisher agent:** writes plan artifacts and pushes the latest plan to the public Worker

## Quick start

Requires **Python 3.10+**.

```bash
# 1. Install (from the repo root)
pip install -e .

# 2. Install Playwright + Chromium (optional, for authenticated session capture)
pip install playwright
playwright install chromium

# 3. See the available agent commands
fplbot agent --help

# 4. Run one agent loop (dry-run by default — computes & explains, no writes)
fplbot agent plan --gameweek <GW> --entry-id <YOUR_ENTRY_ID>

# 5. Publish the plan to the public Worker (confirm mode).
#    Requires the Worker publish URL and shared secret (set in .env).
fplbot agent plan --gameweek <GW> --entry-id <YOUR_ENTRY_ID> --confirm

# 6. Read the latest published plan and Worker health
fplbot agent status
```

Example plan output (`data/plan.md`):

```text
# FPL.bot Weekly Plan — Gameweek 18
Generated: 2026-12-28T15:00:00Z | Deadline: 2026-12-29T18:00:00Z
Authenticated session: no (public data only)
Squad source: public-picks

## Summary
4 transfer(s); -12pt hit; expected +25.2 EP over 2 GWs | Haaland: ep 7.8 x fixture 0.50 x opposition 1.00 x form 1.00 = 3.89 | hold: no chip improves expected value

## Chip
- Hold in gameweek n/a
- hold: no chip improves expected value

## Transfers
- OUT Player A -> IN Player B (£+1.2)
- OUT Player C -> IN Player D (£-0.5)
- Hit cost: 12 pts
- Expected gain (2 GWs): 25.2 EP

## Captain
- Haaland (score 3.89)
- Haaland: ep 7.8 x fixture 0.50 x opposition 1.00 x form 1.00 = 3.89

> This is a recommendation. Review before making changes to your FPL team.
```

### Required environment variables (publish step)

Step 5 requires two env vars, which are **not** optional for publishing:

| Variable | Purpose |
|---|---|
| `FPLBOT_PUBLISH_URL` | Public Worker API URL, e.g. `https://fplbot-data-pipeline.fpl-bot.workers.dev` |
| `FPLBOT_API_TOKEN` | Shared secret for `POST /api/plan` (set as a Worker secret) |

Add them to `.env` (see `.env.example`) — `fplbot agent plan` loads `.env`
automatically, so they need not be exported in the shell — before running
`fplbot agent plan --confirm`.

## Architecture

```
┌─────────────────────────────┐      ┌────────────────────────────────┐
│  Cloudflare Worker          │      │  Agent Core (Python)           │
│  fplbot-data-pipeline       │◄────►│  observe → orient → decide →   │
│  (KV cache + REST API)      │      │  act → journal                 │
└──────────┬───────────────────┘      └────────────┬──────────────────┘
           │                                       │
           ▼                                       ▼
┌─────────────────────────┐      ┌────────────────────────────────┐
│  FPL API (free, public) │      │  Playwright browser            │
│  bootstrap/static       │      │  (optional auth session capture) │
│  fixtures / elements    │      │  for legacy /my-team/ flows      │
└─────────────────────────┘      └────────────────────────────────┘
```

The computation (CBC MILP via `mip`, scikit-learn) stays **local** — the
Workers JavaScript/WASM runtime cannot execute native compiled extensions.
Cloudflare Workers hosts the public agentic site (static assets) and serves the
JSON API.

## Public agentic site (challenge conformance)

The public site satisfies the Open Agentic Web Challenge conformance package:

| Requirement | Where it lives |
|---|---|
| `agent-network.json` (conforming, public) | `agent-network.json`, served from the dashboard Worker |
| Browser runtime | Dashboard agent interface page (`/agent`) — JS client calling the Worker API |
| Interaction interface | Same page: view the latest plan, trigger/read a run via the Worker API |
| Public URL | Dashboard Worker (`https://fplbot-dashboard.fpl-bot.workers.dev`) |

The descriptor declares the manager and four specialist agents (data, strategy,
optimization, publisher), their capabilities, invocation endpoints and the
recommend-first safety posture.

## Safety & platform terms

- **Default dry-run:** no writes to the FPL account unless `--confirm` is passed
- **No silent writes:** saving transfers or playing a chip requires explicit confirmation
- **Session hygiene:** the authenticated Playwright session (`storage_state.json`) is local-only and gitignored — never committed
- **Courtesy:** cache-first reads, ≥1 second between remote calls, no parallel hammering of the FPL API
- **Fail loud:** schema drift, 5xx or empty responses are logged and skipped — never guessed

These boundaries are stated deliberately: the agent demonstrates it *can* act,
while showing restraint about what it does automatically. Automated writes to
FPL remain disabled in v1 regardless of remaining time, because platform-terms
diligence and account safety outrank the marginal wow factor.

## Development commands

```bash
pip install -e ".[dev]"   # pytest, ruff, black, mypy
make test                 # pytest test suite
make check                # ruff + format check
fplbot agent plan --gameweek 17 --confirm   # publish a plan to the Worker
fplbot full 17 --budget 100                 # full end-to-end agent workflow
npx wrangler deploy       # deploy the Worker (requires CLOUDFLARE_API_TOKEN)
```

## Documentation

| Guide | What's inside |
|---|---|
| [Challenge plan](FPL_bot_Agentic_Web_Challenge_21_Day_Plan.md) | 21-day implementation plan |
| [Challenge checklist](docs/challenge-checklist.md) | Devpost submission requirements mapped to build days |
| [Agent spec](docs/agent-spec.md) | One-page agent specification |
| [Agent logic](docs/agent-logic.md) | Transfer scoring formulas, weights, rationale template |
| [Chip policy](docs/chip-policy.md) | Chip-to-signal mapping (WC/FH/BC/TC) |
| [API map](docs/api-map.md) | FPL endpoint map with auth column |
| [ADR-001](docs/adr/001-browser-strategy.md) | Playwright over Selenium |
| [ADR-002](docs/adr/002-optimizer-integration.md) | Optimizer adapter contract |
| [ADR-003](docs/adr/003-deployment.md) | Local engine + Cloudflare front |
| [Runbook](docs/runbook.md) | Commands that work; local cron + GitHub Actions scheduler |

## Limitations (known, documented)

- The solver (CBC MILP + scikit-learn) runs locally; the Workers runtime cannot execute native extensions, so there is no Worker-side computation
- Automated writes to FPL are disabled in v1 (recommend-first; `--confirm` publishes to the Worker only)
- The legacy authenticated `/my-team/` session required a one-time interactive Playwright login capture; squad state now reads from the public `/api/entry/{id}` endpoint
- Predicted points are estimates; the chip engine treats them as ordinal signals, not precise totals
- The agent interface is a demonstration of the conformance package; real write automation awaits platform-terms review

## Demo video

A short video showing the project running in a browser — the public site, a
plan run, the transfer/captaincy/chip rationales, the decision journal and
`agent-network.json` — is recorded for the Devpost submission. (Add the public
link here once it's uploaded.)

## Contributing & license

Bug reports, feature ideas, and pull requests are welcome. Licensed under
[Apache-2.0](LICENSE).
