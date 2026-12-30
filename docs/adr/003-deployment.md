# ADR-003 — Deployment: Local Engine + Cloudflare Worker Front

**Date:** Fri Jan 8, 2026 (Day 18)  
**Status:** Accepted  
**Owners:** FPL.bot agent workstream

## Context

FPL.bot already deploys to Cloudflare. The question is which parts of the
agent belong on the platform versus where the computation lives.

The decisive fact is runtime compatibility: the CBC-backed `mip` solver and
scikit-learn models rely on native compiled extensions that the Cloudflare
Workers JavaScript/WASM runtime cannot execute. Porting a mixed-integer
solver to JavaScript would be a rewrite the timeline forbids. So the
computation stays local, and the platform does what it's already good at:
hosting a public site and serving JSON.

## Decision (local engine, platform front)

**The Python engine computes plans locally; Cloudflare Workers hosts the public
agentic site (static assets) and serves the latest plan JSON and a run API
from KV.**

- **Local Python engine:** CBC MILP + scikit-learn run as-is. The orchestrator
  (Day 15) computes the weekly plan and writes `data/plan.json` / `data/plan.md`.
  A `publish` step pushes the latest plan to the Worker (`POST /api/plan`).
  Scheduling is local cron (or GitHub Actions cron; Day 17).
- **Cloudflare Worker (`src/index.ts`):** already serves FPL API data from KV.
  Extended with `/api/plan` (GET latest plan, POST to store a plan). KV namespace
  `FPL_KV` holds the latest agent plan. (`/api/run` was removed in v1.)
- **Cloudflare Workers dashboard (static assets):** gains an agent interface
  page that loads `agent-network.json`, renders the latest plan, and lets a
  user — or another agent — trigger and read a plan run through the Worker API.

## Why not Worker-only?

| Axis | Local engine + Worker front | Worker-only |
|---|---|---|
| MILP / ML | Full: mip/CBC + scikit-learn run as-is | Not viable: native extensions can't run on Workers |
| Public interface | Workers dashboard (static assets) = agentic site | Natural fit, but no engine behind it |
| Challenge conformance | Descriptor + runtime + interface all on Workers; engine callable via Worker API | Descriptor trivially hosted; conformance incomplete without agent computation |
| Scheduling | Local cron / GitHub Actions cron | Worker Cron Triggers (but nothing heavy to schedule) |

## Conformance package (public URL)

| Requirement | Where it lives |
|---|---|
| `agent-network.json` | Root of the repo, served from the dashboard Worker (public URL) |
| Browser runtime | Dashboard agent interface page (JS client calling the Worker API) |
| Interaction interface | Same page: view latest plan, trigger/read a run via Worker API |
| Plan artifact | Worker KV, served at `/api/plan`, pushed by the local `publish` step |

## Related

- Day 15: deployment decision (local engine)
- Day 17: scheduler (local cron + GitHub Actions)
- Day 18: `agent-network.json`, Worker `/api/plan`, dashboard agent page (`/api/run` removed in v1)
