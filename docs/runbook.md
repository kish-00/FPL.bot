# FPL.bot Agent Runbook (Day 17)

Actual commands that work for running the agent on a schedule.

## Prerequisites

```bash
# From the repo root
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install playwright
playwright install chromium
```

## Run the agent once (dry-run, recommended first)

```bash
# Dry-run: computes and explains a plan, writes nothing.
python -m fplbot.cli.main agent plan --entry-id <YOUR_ENTRY_ID>

# Publish the plan to the public Worker (requires FPLBOT_API_TOKEN set):
python -m fplbot.cli.main agent plan --entry-id <YOUR_ENTRY_ID> --confirm
```

Outputs (confirmed runs only):
- `data/plan.json` — machine-readable weekly plan
- `data/plan.md` — human-readable weekly plan
- `state/last_run.json` — last run metadata (idempotency)
- `state/journal.md` — structured decision journal

Dry-run computes and explains without touching `state/last_run.json` or
writing plan artifacts, so a subsequent `--confirm` run still publishes.

## Schedule locally (cron)

FPL deadlines are typically Saturday ~11:00 UTC. Run the agent daily ahead of
the deadline so a fresh plan is always available:

```bash
# Edit your crontab
crontab -e

# Daily at 09:00 UTC (ahead of the Saturday deadline)
0 9 * * * python -m fplbot.cli.main agent plan --entry-id <YOUR_ENTRY_ID> --confirm >> fplbot-agent.log 2>&1
```

Replace `python` with the path to your virtualenv's Python, `<YOUR_ENTRY_ID>`
with your FPL entry id, and set `FPLBOT_API_TOKEN` in the cron environment so
the confirmed plan can be published to the Worker.

## Schedule on a machine that isn't always on (GitHub Actions)

If your local machine isn't always on, use the GitHub Actions cron in
`.github/workflows/scheduler.yml` (runs daily at 09:00 UTC, plus manual
`workflow_dispatch`). Set `FPLBOT_PUBLISH_URL` (the public Worker API
URL) and `FPLBOT_API_TOKEN` as repository secrets. `FPL_ENTRY_ID` is
optional and personal: set it to the operator's own FPL entry ID to
publish a plan for that squad, and leave it unset otherwise — site
visitors supply their own entry ID in the dashboard, and the scheduler
never publishes a plan for a hard-coded/demo entry. If any publish
setting is missing the scheduled run degrades to dry-run (plan
computed, nothing published) with a warning annotation, instead of
failing.

## Idempotency

Re-running the same gameweek produces no duplicate actions: the state store
(`state/last_run.json`) remembers the last processed gameweek, and a re-run
with unchanged data is skipped (verified by the Day 17 double-run test).

## Write actions (confirm mode)

The agent is **recommend-first** and **dry-run by default**: it computes and
explains a plan without touching your FPL account. Write actions (saving
transfers, playing a chip) require explicit confirm mode and, even then, the
runbook expects a human to review the plan first.

## Troubleshooting

| Problem | Fix |
|---|---|
| `playwright` browser missing | `playwright install chromium` |
| Entry not found via /api/entry/{id} | Verify the entry id is public; the Worker proxies public FPL entry data without auth |
| Network flaky | Guardrails retry with backoff (Day 16); cache-first reads |
| Solver can't form a squad | Agent falls back to HOLD (Day 16 reliability) |
