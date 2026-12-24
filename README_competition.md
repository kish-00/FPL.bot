# FPL.bot — Open Agentic Web Challenge Entry

**Challenge:** Open Agentic Web Challenge by Cognizant  
**Platform:** Devpost  
**Deadline:** January 11, 2027  
**Project:** FPL.bot — Autonomous Fantasy Premier League Agent  
**Repository:** https://github.com/kish-00/FPL.bot  

---

## 🎯 Project Summary

FPL.bot is an autonomous agentic web system for Fantasy Premier League management. It extends the existing FPL.bot optimization suite with browser automation and agent logic to autonomously navigate the FPL website, optimize squad selection, recommend transfers, optimize chip timing (WC/FH/BC/TC), and select captains for each gameweek.

### What This Entry Does

| Capability | Implementation | Status |
|------------|---------------|--------|
| Browser automation (navigate FPL website) | Playwright + Python | ✅ Built |
| Squad optimization | CBC MILP solver via `mip` package | ✅ Existing + Extended |
| Transfer recommendations | Form + fixture difficulty analysis | ✅ Built |
| Chip timing optimization (WC/FH/BC/TC) | Fixture difficulty matrix across 38 gameweeks | ✅ Built |
| Captain / Vice-captain selection | Form × fixture × opposition strength | ✅ Built |
| FPL data fetching | Official FPL API (free, no auth) | ✅ Existing |
| ML predictions (xP, form, price change) | scikit-learn local models | ✅ Existing |
| Cloudflare Worker deployment | wrangler.jsonc configured (free tier) | ✅ Existing |

---

## 🏗 Architecture

```
┌──────────────────────────┐      ┌────────────────────────────┐
│ Cloudflare Worker        │      │ Agent Core (Python)        │
│ fplbot-data-pipeline     │◄────►│ data → agent → ml → output │
│ (cron refresh + REST)    │      │ transfers/chips/captain    │
└──────────┬───────────────┘      └────────────┬───────────────┘
            │                                   │
            ▼                                   ▼
┌──────────────────────────┐      ┌────────────────────────────┐
│ FPL API (free)           │      │ Playwright Browser         │
│ bootstrap-static         │      │ Navigation & Data Extract  │
│ fixtures / gameweeks     │      │ DOM Interaction            │
└──────────────────────────┘      └────────────────────────────┘
```

---

## 📋 Submission Requirements Met

| Challenge Requirement | How We Meet It |
|----------------------|----------------|
| Autonomous web agent | Playwright navigates FPL website autonomously |
| Decision logic | Transfer/chip/captain agents make decisions from data |
| Public-facing demo | Cloudflare Worker REST endpoints |
| Open source | MIT/Apache-2.0 license, public GitHub |
| Free tier only | No paid APIs, Cloudflare free tier |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- `pip install -e .`
- `pip install playwright` + `playwright install`
- (Optional) Cloudflare CLI `wrangler` for Worker deployment

### Run the Agent

```bash
# 1. Install dependencies
pip install -e .

# 2. Install Playwright browser
playwright install

# 3. Run the agent
python -m fplbot.cli agent --gameweek 28 --budget 100

# 4. Output: Squad + transfers + chips + captain recommendations
```

### Deploy Worker (Optional)

```bash
cd /home/kish/Documents/projects/competitions/fpl-bot-agentic-web-challenge
npx wrangler deploy
```

---

## 📁 Repository Structure

```
fpl-bot-agentic-web-challenge/
├── README_competition.md     # This file - challenge entry docs
├── pyproject.toml            # Python package metadata
├── Makefile                  # Dev commands
├── wrangler.jsonc            # Cloudflare Worker config
├── .env.example              # Configuration template
├── fplbot/                   # Python package (agent + optimizer)
│   ├── cli/main.py           # Typer CLI entrypoint
│   ├── core/models.py        # Player, Squad, OptimizationResult
│   ├── data/                 # FPL API client + cache
│   ├── optimize/             # CBC MILP optimizer
│   ├── ml/                   # ML predictions (xP, form, price)
│   ├── agents/               # NEW: Agentic web agents
│   │   ├── draft_agent.py    # Squad selection agent
│   │   ├── transfer_agent.py # Transfer recommendations
│   │   ├── chip_agent.py     # Chip timing optimization
│   │   └── captain_agent.py  # Captain selection
│   └── agents_web/           # NEW: Browser automation
│       ├── playwright_client.py  # Playwright wrapper
│       ├── fpl_navigation.py     # FPL website navigation
│       └── data_extraction.py    # DOM data extraction
├── tests/                    # pytest suite
├── dashboard/                # React + Vite frontend
├── docs/                     # Architecture & API docs
├── data/                     # Local data cache
├── src/                      # Cloudflare Worker (TypeScript)
├── submission/               # Competition submission artifacts
└── .github/workflows/ci.yml  # CI + deploy
```

---

## 📊 Success Metrics

| Metric | Target |
|--------|--------|
| Squad selection accuracy | Beats random selection by 15%+ |
| Transfer expected point gain | +2 EP per transfer vs baseline |
| Chip timing | Identifies WC/FH windows correctly |
| Captain picks | Beats "always pick highest average" |
| End-to-end workflow | Complete from data fetch to output |

---

## 📅 Challenge Timeline

| Phase | Dates | Activities |
|-------|-------|------------|
| Foundation | Dec 24 - Jan 2 | Playwright setup, DOM analysis, ML integration |
| Core Features | Jan 3 - Jan 9 | Transfer agent, chip agent, captain agent |
| Polish + Deploy | Jan 10 - Jan 11 | Full workflow, deployment, submission |

---

## 📬 Contact

- **Repository:** https://github.com/kish-00/FPL.bot  
- **Challenge Entry:** Open Agentic Web Challenge by Cognizant  
- **License:** Apache-2.0  
