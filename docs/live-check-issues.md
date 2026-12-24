# Live-Check Issues — Resolved

Both live-check issues from Day 21 are now fixed and verified.

## Live URLs

| Service | URL | Status |
|---|---|---|
| Agent site | https://fplbot-dashboard.fpl-bot.workers.dev/agent | ✅ 200 |
| Agent descriptor | https://fplbot-dashboard.fpl-bot.workers.dev/agent-network.json | ✅ 200 |
| Worker API | https://fplbot-data-pipeline.fpl-bot.workers.dev | ✅ 200 |
| Worker health | https://fplbot-data-pipeline.fpl-bot.workers.dev/api/health | ✅ 200 (`kv: true`) |
| Latest plan | https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan | ✅ 200 (published) |

## What was wrong and how it was fixed

### 1. Pages hostname not resolving
- **Original issue:** `fplbot-dashboard.pages.dev/agent` returned 000.
- **Fix:** The Pages project (now Pages-in-Workers) was created under the
  account and deployed with Workers Static Assets (`dashboard/wrangler.jsonc`,
  `assets.directory = ./dist`, `not_found_handling = single-page-application`).
  Deployed at `https://fplbot-dashboard.fpl-bot.workers.dev`.
- The `*/index.html 200` `_redirects` rule was rejected as an infinite loop by
  the new Pages-in-Workers runtime, so SPA routing is handled by
  `not_found_handling: single-page-application` instead.
- `agent-network.json` is published at the site root so the Agent page can load
  the descriptor.

### 2. Worker `/api/plan` 404
- **Original issue:** `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returned 404.
- **Fix:**
  1. Removed imports of missing modules (`./kv`, `./understat`, `./schema`) and
     inlined the cache/Understat helpers in `src/index.ts`.
  2. Added a real KV namespace (`FPL_KV`, id `12da7de6a3c143159b4fb2b0486c21c1`)
     to `wrangler.jsonc` so cache, plan and run state persist across isolates
     (in-memory fallback remains when unbound).
  3. Allowed `POST` in CORS preflight so the dashboard can publish/run.
  4. Removed the cron trigger block that failed on the free plan (0 cron
     triggers allowed); scheduling is handled by the runbook cron / GitHub
     Actions.
  5. Deployed the Worker and published `data/plan.json` via `POST /api/plan`.

## Verification commands

```bash
curl -s https://fplbot-data-pipeline.fpl-bot.workers.dev/api/health
curl -s https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan
curl -s -X POST https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan \
  -H "Content-Type: application/json" --data-binary @data/plan.json
curl -s https://fplbot-dashboard.fpl-bot.workers.dev/agent-network.json
```

## Deployment commands (reproducible)

```bash
export CLOUDFLARE_API_TOKEN="$(cat ~/.config/fplbot/cf_token)"

# Worker
cd /home/kish/Documents/projects/competitions/fpl-bot-agentic-web-challenge
npx wrangler deploy

# Dashboard (Workers Static Assets)
cd dashboard
npm run build
npx wrangler deploy
```
