# FPL.bot — Demo Video Script (Day 20)

**Target length:** under two minutes  
**Format:** screen recording of the project running in a browser, with human
narration  
**Platform:** YouTube, public link (recorded on the Devpost submission form)  
**Copyright:** no third-party trademarks or copyrighted material in frame

---

## Script (approx. 110-130 words spoken at a measured pace)

### 0:00–0:15 — Hook + the problem
**[Screen: browser opens to the FPL.bot agentic site, `/agent` page]**

"Fantasy Premier League managers face a constant stream of decisions —
transfers, captaincy, chips — and spending a chip on the wrong week can cost a
season. FPL.bot is an autonomous agent that makes those decisions for you,
explains its reasoning, and runs on a schedule."

### 0:15–0:35 — The public agentic site
**[Screen: mouse over the agent-network.json descriptor, then the agent network
card showing manager + four specialists]**

"This is the public agentic website. It declares an agent network — a manager
agent coordinating a data agent, a strategy agent, an optimization agent and a
publisher agent — all described in a conforming agent-network.json, runnable in
the browser, and callable by other agents through a public Worker API."

### 0:35–0:55 — Trigger a plan run
**[Screen: click "Trigger agent run"; the run status polls from queued →
complete]**

"With one click the agent runs its observe, orient, decide, act, journal loop.
It fetches live FPL data, checks the deadline, free transfers and chips
remaining, then decides transfers, captaincy and chip timing."

### 0:55–1:25 — The plan with rationales
**[Screen: latest plan appears; narrator reads the transfer, captain and chip
rationales aloud]**

"The plan recommends transfers with reasons — for example, selling an
out-of-form player with a hard fixture run and buying an in-form replacement
with an easy run. It picks a captain with a transparent score: form times
fixture times opposition. And it times chips — wild card, free hit, bench
boost or triple captain — only when the signals line up."

### 1:25–1:45 — Journal + safety
**[Screen: the decision journal (state/journal.md) and the safety badge]**

"Every decision is journaled with its rationale, so runs are auditable and
idempotent. The agent is recommend-first: it computes and explains without
touching your FPL account. Writes require explicit confirmation, and the
authenticated session stays local and is never committed."

### 1:45–2:00 — Close
**[Screen: the agent interface, agent-network.json, and the repo URL]**

"FPL.bot is open source, runs on the free tier, and is submitted to the Open
Agentic Web Challenge. The code, descriptor and live site are linked below."

---

## Shots required (screenshots / B-roll)

1. Browser opening the agentic site (`/agent`)
2. agent-network.json descriptor rendered
3. Agent network card (manager + 4 specialists with capabilities)
4. Clicking "Trigger agent run" and the run status polling
5. Latest plan JSON displayed (transfers, captain, chip)
6. Narrator reading a transfer rationale and a captain rationale
7. Decision journal (state/journal.md)
8. Safety badge ("Default mode: dry-run")
9. Repo URL and Devpost link

## Narration notes

- Speak in your own voice; no scripted "AI" hype — plain, honest explanation
- Keep it under two minutes; cut anything that doesn't show the product running
- No third-party trademarks, logos or copyrighted material in frame beyond the
  incidental FPL interface in the background (incidental and transformative)

## Upload checklist (Day 20)

- [ ] Video recorded in one take, under two minutes
- [ ] Uploaded to YouTube, public visibility
- [ ] Public URL copied to the Devpost submission form
- [ ] No third-party copyrighted material in frame
- [ ] At least three screenshots exported (site, plan, journal/descriptor)
