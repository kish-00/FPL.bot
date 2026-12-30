# Devpost Submission Text — FPL.bot (copy-paste ready)

**Project title:** FPL.bot — Autonomous Fantasy Premier League Agent  
**Challenge:** Open Agentic Web Challenge (Cognizant · Devpost)  
**Repository:** https://github.com/kish-00/FPL.bot  
**Live site:** https://fplbot-dashboard.fpl-bot.workers.dev/agent  
**Video:** [public YouTube link — see Day 20]  
**License:** Apache-2.0

---

## Project summary

FPL.bot turns a Fantasy Premier League optimization suite into a
browser-native autonomous agent for the Open Agentic Web Challenge. Rather
than a script that crunches numbers, FPL.bot becomes an **agent network that
agentifies the Fantasy Premier League website**: a manager agent coordinates
specialist agents for data, transfers, captaincy and chips, declared in a
public agent-network descriptor, runnable and observable in the browser, and
callable by (and useful to) other agents.

---

## Features and functionality

- **Observe:** refreshes the FPL API cache (players, fixtures, element
  summaries) and validates schemas
- **Orient:** establishes gameweek state — deadline countdown, free
  transfers, chips remaining (from the public `/api/entry/{id}` endpoint)
- **Decide:** chip timing (Wildcard / Free Hit / Bench Boost / Triple
  Captain), transfer recommendations and captaincy, each with rationale
  strings
- **Act:** writes plan.json / plan.md; publishes the latest plan to the
  public Worker; appends a decision-journal entry
- **Journal:** structured audit trail so runs are auditable and idempotent
- **Public agentic site:** agent-network.json descriptor, browser runtime
  and interaction interface on Cloudflare Workers; Worker serves the latest
  plan and a run API
- **Safety:** recommend-first, dry-run by default, explicit confirm mode for
  writes, cache-first reads, local-only gitignored session

---

## How it was built

Built over 21 two-hour sessions (42 hours) in three phases:

- **Phase 1 — Foundations:** endpoint map with auth column, disk cache with
  TTL, Playwright browser automation with storage_state session persistence,
  fixture-difficulty matrix (blank/double detection), optimizer adapter
  around the existing CBC MILP solver (solver code untouched)
- **Phase 2 — Agent Intelligence:** weighted transfer scoring (form ×
  fixture × availability), captaincy scoring (form × fixture × opposition),
  chip signal detection and lookahead timing, and an orchestrator running
  the observe → orient → decide → act → journal loop
- **Phase 3 — Ship and Submit:** guardrails (dry-run default, confirm mode,
  rate limiting, retries, schema validation), idempotent scheduled runs
  (local cron + GitHub Actions), public agentic site, demo video, Devpost
  package

The computation (CBC MILP + scikit-learn) stays local; Cloudflare Workers
hosts the public site and serves JSON — a deliberate split because native
solver extensions cannot run on the Workers runtime.

---

## Challenges

- Making the CBC MILP solver and scikit-learn available to an agent without
  rewriting them → solved via the adapter pattern (ADR-002)
- Choosing a browser-automation tool → Playwright, for storage_state session
  persistence and the API request context (ADR-001)
- Running native solvers on Cloudflare → kept local, platform serves JSON
  (ADR-003)
- Keeping the agent safe to leave unattended → recommend-first, dry-run by
  default, confirm mode (Day 16 guardrails)

---

## Accomplishments

- Public agentic site with a conforming agent-network.json, browser runtime
  and interaction interface
- Complete weekly plan (transfers, captain, chip) generated from live FPL
  data with rationales
- Idempotent scheduled runs verified by double-run testing
- 147 passing tests; recommendation-first safety posture documented

---

## What is next

- Enable confirmed writes to FPL after platform-terms review
- Live authenticated /my-team/ session (requires one-time interactive login) — superseded by public `/api/entry/{id}` squad reads
- Mobile-friendly agent interface
- Otari integration

---

## Open source

Repository is public and licensed under Apache-2.0 (OSI-approved). No API
keys or paid accounts required. The authenticated Playwright session
(`storage_state.json`) is gitignored and never committed.
