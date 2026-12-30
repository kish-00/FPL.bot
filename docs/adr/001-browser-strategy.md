# ADR-001 — Browser Automation: Playwright over Selenium

**Date:** Tue Dec 29, 2026 (Day 6)  
**Status:** Accepted  
**Owners:** FPL.bot agent workstream

## Context

FPL.bot needs to (a) read public FPL API JSON and (b) read the manager's
team state. Originally this used authenticated `/my-team/{entry_id}/` (session
cookies required); it was superseded by the Worker's public `/api/entry/{id}`
proxy, which serves squad state without authentication. Most data is public
JSON, so a plain HTTP client suffices; the browser is only needed for
demonstrating real web interaction.
navigation).

We evaluated Playwright versus Selenium WebDriver against the axes that matter
for this project.

## Decision

**Use Playwright.** Navigation is **API-first**: public JSON endpoints are
fetched through Playwright's API request context (or plain HTTP), never by
scraping rendered tables. The browser is launched headed exactly once to
capture the login state (`storage_state.json`), and headless thereafter for
session validation.

## Evidence (observed Days 3-4)

| Axis | Observation | Winner |
|---|---|---|
| Wait handling | Playwright auto-waits on every action; elements are actionable before interaction. Selenium needs explicit/implicit waits hand-coded — the classic flakiness source. | Playwright |
| Session persistence | `storage_state` saves cookies + localStorage in one call (Day 4 became a ~45-minute task). Selenium cookie juggling is manual; no single-file equivalent. | Playwright |
| HTTP inside browser session | Playwright's built-in API request context shares cookies with the page automatically — one HTTP pathway. Selenium needs a separate client + manual cookie transfer. | Playwright |
| Setup | `pip install playwright` + `playwright install chromium`; browsers bundled. Selenium needs per-browser drivers (Selenium Manager helps, but more moving parts). | Playwright |
| Async + sync | Both first-class in Playwright's Python API. Selenium is sync-oriented; async needs third-party wrappers. | Playwright |
| Maturity / ecosystem | Selenium is more mature with a larger community. Playwright is newer but actively developed with excellent tracing/codegen. | Selenium (minor) |

## Alternatives considered

**Selenium WebDriver** — workable fallback. Nothing in this plan is impossible
with it, but every auth-related task costs more setup, and the plan rewards
the session-persistence + single-HTTP-pathway trade Playwright offers. Selenium
remains the documented fallback if Playwright's Chromium cannot be provisioned
in a target environment.

## Consequences

- **Positive:** One interactive login capture (headed) then fully headless
  operation; `storage_state.json` is gitignored (credentials never committed);
  auto-waiting removes most beginner flakiness; API request context keeps the
  observe step to one HTTP pathway.
- **Negative:** Playwright is newer than Selenium; a smaller community if
  browser-specific issues arise. Mitigated by keeping the browser usage
  minimal (login capture + session validation only).
- **Navigation policy (API-first):**
  1. Public JSON endpoints via request context / plain HTTP — never scrape rendered tables.
  2. Browser only for identity: headed once for login capture, headless for session validation and any future confirmed write.
  3. Courtesy always: cache-first reads, ≥1 second between remote calls, no parallel hammering.

## Related

- ADR-002: Optimizer Integration via Adapter (Day 7)
- Day 4: `fplbot/agent/session_manager.py` implements the storage_state flow
- Chapter 8 of the 21-day plan: full Playwright vs Selenium comparison
