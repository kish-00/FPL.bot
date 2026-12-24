# Live-Check Issues — Day 21

Two critical conformance items need fixing before recording the video and submitting to Devpost:

## 1. Pages hostname not resolving
- **Issue:** `fplbot-dashboard.pages.dev/agent` returns 000 (connection refused)
- **Cause:** Pages project has no deployed dist — `npx wrangler pages deploy dist --project-name fplbot-dashboard` has not been run
- **Fix:** Deploy the Pages dashboard. See `docs/runbook.md` for the local cron setup command.

## 2. Worker `/api/plan` 404
- **Issue:** `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returns 404
- **Cause:** Plan routes are defined in `src/index.ts` but the Worker has not been re-deployed after the latest changes, and/or the KV `agent_plan` key has not been populated
- **Fix:** 
  1. Ensure `src/index.ts` has the `/api/plan` and `/api/run` routes (they are already coded — see lines 86-230)
  2. Deploy the Worker: `npx wrangler deploy --temporary` (then fix the `./understat` and `./kv` import issues)
  3. Publish the plan: call `POST /api/plan` with `{gameweek, chip, transfers, rationale_summary}`
  4. Re-deploy the Worker after any code change

**Both are core conformance requirements.** Fix before recording the video.

---

## Fix Checklist (before recording)

- [ ] Deploy Pages: `npx wrangler pages deploy dist --project-name fplbot-dashboard` (from the `dashboard/` dir after `npm install && npm run build`)
- [ ] Deploy Worker with plan routes: fix `./understat` import issue in `src/index.ts`, then `npx wrangler deploy --temporary`
- [ ] Publish a plan: `POST /api/plan` with `{gameweek, chip, transfers, rationale_summary}`
- [ ] Verify: `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returns stored plan
- [ ] Verify: `GET https://fplbot-dashboard.pages.dev/agent` loads the agent interface

# Live-Check Issues — Day 21

Two critical conformance items need fixing before recording the video and submitting to Devpost:

## 1. Pages hostname not resolving
- **Issue:** `fplbot-dashboard.pages.dev/agent` returns 000 (connection refused)
- **Cause:** Pages project has no deployed dist — `npx wrangler pages deploy dist --project-name fplbot-dashboard` has not been run
- **Fix:** Deploy the Pages dashboard. See `docs/runbook.md` for the local cron setup command.

## 2. Worker `/api/plan` 404
- **Issue:** `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returns 404
- **Cause:** Plan routes are defined in `src/index.ts` but the Worker has not been re-deployed after the latest changes, and/or the KV `agent_plan` key has not been populated
- **Fix:** 
  1. Ensure `src/index.ts` has the `/api/plan` and `/api/run` routes (they are already coded — see lines 86-230)
  2. Deploy the Worker: `npx wrangler deploy --temporary` (then fix the `./understat` and `./kv` import issues)
  3. Publish the plan: call `POST /api/plan` with `{gameweek, chip, transfers, rationale_summary}`
  4. Re-deploy the Worker after any code change

**Both are core conformance requirements.** Fix before recording the video.

---

## Fix Checklist (before recording)

- [ ] Deploy Pages: `npx wrangler pages deploy dist --project-name fplbot-dashboard` (from the `dashboard/` dir after `npm install && npm run build`)
- [ ] Deploy Worker with plan routes: fix `./understat` import issue in `src/index.ts`, then `npx wrangler deploy --temporary`
- [ ] Publish a plan: `POST /api/plan` with `{gameweek, chip, transfers, rationale_summary}`
- [ ] Verify: `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returns stored plan
- [ ] Verify: `GET https://fplbot-dashboard.pages.dev/agent` loads the agent interface

# Live-Check Issues — Day 21

Two critical conformance items need fixing before recording the video and submitting to Devpost:

## 1. Pages hostname not resolving
- **Issue:** `fplbot-dashboard.pages.dev/agent` returns 000 (connection refused)
- **Cause:** Pages project has no deployed dist — `npx wrangler pages deploy dist --project-name fplbot-dashboard` has not been run
- **Fix:** Deploy the Pages dashboard. See `docs/runbook.md` for the local cron setup command.

## 2. Worker `/api/plan` 404
- **Issue:** `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returns 404
- **Cause:** Plan routes are defined in `src/index.ts` but the Worker has not been re-deployed after the latest changes, and/or the KV `agent_plan` key has not been populated
- **Fix:** 
  1. Ensure `src/index.ts` has the `/api/plan` and `/api/run` routes (they are already coded — see lines 86-230)
  2. Deploy the Worker: `npx wrangler deploy --temporary` (then fix the `./understat` and `./kv` import issues)
  3. Publish the plan: call `POST /api/plan` with `{gameweek, chip, transfers, rationale_summary}`
  4. Re-deploy the Worker after any code change

**Both are core conformance requirements.** Fix before recording the video.

---

## Fix Checklist (before recording)

- [ ] Deploy Pages: `npx wrangler pages deploy dist --project-name fplbot-dashboard` (from the `dashboard/` dir after `npm install && npm run build`)
- [ ] Deploy Worker with plan routes: fix `./understat` import issue in `src/index.ts`, then `npx wrangler deploy --temporary`
- [ ] Publish a plan: `POST /api/plan` with `{gameweek, chip, transfers, rationale_summary}`
- [ ] Verify: `GET https://fplbot-data-pipeline.fpl-bot.workers.dev/api/plan` returns stored plan
- [ ] Verify: `GET https://fplbot-dashboard.pages.dev/agent` loads the agent interface

