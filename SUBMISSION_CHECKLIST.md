# Submission Checklist — Open Agentic Web Challenge

**Deadline:** January 11, 2027  
**Challenge:** Open Agentic Web Challenge by Cognizant  
**Project:** FPL.bot — Autonomous Fantasy Premier League Agent  

---

## 📋 Pre-Submission Checklist

### Core Functionality
- [ ] Agent can navigate FPL website (Playwright browser automation)
- [ ] Agent can optimize squad selection using existing CBC MILP solver
- [ ] Agent can recommend transfers (IN/OUT based on form + fixture difficulty)
- [ ] Agent can optimize chip timing (WC/FH/BC/TC across 38 gameweeks)
- [ ] Agent can recommend captain/vice-captain each gameweek
- [ ] Full end-to-end workflow executes without errors

### Code Quality
- [ ] All agent modules import correctly: `fplbot.agents.*`
- [ ] CLI commands work: `fplbot agent draft`, `transfers`, `chips`, `captain`, `full`
- [ ] Tests pass: `pytest tests/ -v`
- [ ] Lint passes: `ruff check .`
- [ ] No hardcoded API keys or secrets in code

### Documentation
- [ ] README_competition.md describes the challenge entry
- [ ] SUBMISSION_CHECKLIST.md completed (this file)
- [ ] Architecture documented in docs/
- [ ] Usage examples provided in README
- .env.example present (no real secrets)

### Deployment
- [ ] Cloudflare Worker configured (wrangler.jsonc)
- [ ] `npx wrangler deploy` runs successfully (optional)
- [ ] KV namespace configured if using Worker caching
- [ ] Local script runs without Cloudflare dependency

### Submission Artifacts
- [ ] GitHub repository public and accessible
- [ ] Repository URL submitted to Devpost challenge
- [ ] Demo video or screenshots (if required by challenge)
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
