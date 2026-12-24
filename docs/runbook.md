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
python -m fplbot.agent.orchestrator --entry-id <YOUR_ENTRY_ID>
```

Outputs:
- `data/plan.json` — machine-readable weekly plan
- `data/plan.md` — human-readable weekly plan
- `state/last_run.json` — last run metadata (idempotency)
- `state/journal.md` — structured decision journal

## Schedule locally (cron)

FPL deadlines are typically Saturday ~11:00 UTC. Run the agent daily ahead of
the deadline so a fresh plan is always available:

```bash
# Edit your crontab
crontab -e

# Daily at 09:00 UTC (ahead of the Saturday deadline)
0 9 * * * /home/kish/.venv/bin/python -m fplbot.agent.orchestrator --entry-id <YOUR_ENTRY_ID> >> /home/kish/fplbot-agent.log 2>&1
```

Replace `/home/kish/.venv/bin/python` with your venv's python and `<YOUR_ENTRY_ID>` with your FPL entry id.

## Schedule on a machine that isn't always on (GitHub Actions)

If your local machine isn't always on, use the GitHub Actions cron in
`.github/workflows/scheduler.yml` (runs daily at 09:00 UTC, plus manual
`workflow_dispatch`). Set `FPL_ENTRY_ID` as a repository secret.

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
| `/my-team/` session invalid | Re-run the interactive login capture (Day 4) |
| Network flaky | Guardrails retry with backoff (Day 16); cache-first reads |
| Solver can't form a squad | Agent falls back to HOLD (Day 16 reliability) |
