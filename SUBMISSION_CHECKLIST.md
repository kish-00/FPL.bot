# Submission Checklist — Open Agentic Web Challenge

**Deadline:** January 11, 2027  
**Challenge:** Open Agentic Web Challenge by Cognizant  
**Project:** FPL.bot — Autonomous Fantasy Premier League Agent  

---

## 📋 Pre-Submission Checklist

### Core Functionality
- [x] Agent can navigate FPL website (Playwright browser automation)
- [x] Agent can optimize squad selection using existing CBC MILP solver
- [x] Agent can recommend transfers (IN/OUT based on form + fixture difficulty)
- [x] Agent can optimize chip timing (WC/FH/BC/TC across 38 gameweeks)
- [x] Agent can recommend captain/vice-captain each gameweek
- [x] Full end-to-end workflow executes without errors

### Code Quality
- [x] All agent modules import correctly: `fplbot.agent.*`
- [x] CLI commands work: `fplbot draft/transfers/chips/captain/full` and `fplbot agent plan/run/status`
- [x] Tests pass: `pytest tests/ -v` (147 passed)
- [x] Lint passes: `ruff check .`
- [x] No hardcoded API keys or secrets in code
- [~] Submission ownership audit: entrant Kish-00 authors all commits at HEAD; one historical commit (288d56d, MakaBaka, external PR #39) is an ancestor of HEAD but was reverted (d7f22c8) and reimplemented as entrant-authored code (f275cb4). Git blame at HEAD shows zero external-authored lines. Kept as-is per challenge-checklist rule (reverted + reimplemented before freeze) — do not rewrite history.

### Documentation
- [x] README_competition.md describes the challenge entry
- [x] SUBMISSION_CHECKLIST.md completed (this file)
- [x] Architecture documented in docs/
- [x] Usage examples provided in README
- [x] .env.example present (no real secrets)

### Deployment
- [x] Cloudflare Worker configured (wrangler.jsonc → cloudflare.config.ts)
- [x] `wrangler deploy` runs successfully — Worker `fplbot-data-pipeline` deployed at https://fplbot-data-pipeline.fpl-bot.workers.dev; Pages `fplbot-dashboard` deployed at https://fplbot-dashboard.fpl-bot.workers.dev
- [x] KV namespace configured if using Worker caching
- [x] Local script runs without Cloudflare dependency

### Submission Artifacts
- [x] GitHub repository public and accessible
- [ ] Repository URL submitted to Devpost challenge
- [ ] Demo video or screenshots — 5 screenshots exist (≥3 met); still need <2 min narrated video
- [ ] Challenge submission form completed on Devpost

---

## 🗓 Timeline

| Date | Milestone |
|------|-----------|
| Dec 24 | Workspace setup complete |
| Dec 25-31 | Week 1: Foundation (Playwright, ML integration) |
| Jan 1-7 | Week 2: Core features (transfer, chip, captain agents) |
| Jan 8-10 | Week 3: Polish, testing, deployment |
| Jan 11 | **Submission deadline** |

---

## 🚨 Risk Mitigation

| Risk | Mitigation |
|------|------------|
| FPL website structure changes | Fall back to FPL API endpoints (bootstrap-static, fixtures) |
| Playwright installation fails | Use pip install + playwright install; test headless mode |
| ML model not found | Fall back to FPL ep_next (use_ML=False parameter) |
| Cloudflare deploy fails | Keep as local Python script; submit without Worker |
| Time runs out | Submit core agents (draft + transfers) even if chips/captain incomplete |

---

## 📞 Emergency Contacts

- **Challenge:** Open Agentic Web Challenge by Cognizant (Devpost)
- **Repository:** https://github.com/kish-00/FPL.bot  
- **FPL API:** https://fantasy.premierleague.com/api/bootstrap-static/
