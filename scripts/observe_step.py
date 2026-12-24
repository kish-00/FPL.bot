"""Observe-step prototype (Day 6).

Refreshes the FPL cache, builds the fixture-difficulty matrix and a public
squad-state view (current/next gameweek, deadlines), then lists what is still
missing without the authenticated /my-team/ session. Pure public data — no
login required — so it runs headless end to end.
"""

from __future__ import annotations

from fplbot.agent.fixtures import build_matrix
from fplbot.data.cache import CacheManager
from fplbot.data.fetcher import FPLClient, fetch_fixtures


def main() -> None:
    client = FPLClient()
    cache = CacheManager(cache_dir="data/cache")

    # ── Observe: refresh the public cache ───────────────────────────────
    bootstrap = client.get_bootstrap()
    events = bootstrap.get("events", [])
    current_gw = next((e for e in events if e.get("is_current")), None)
    next_gw = next((e for e in events if e.get("is_next")), None)

    fixtures = fetch_fixtures()
    matrix = build_matrix(fixtures)

    print("=== OBSERVE: public game state ===")
    print(f"Current gameweek: {current_gw['id'] if current_gw else 'none'}")
    print(f"Next gameweek:    {next_gw['id'] if next_gw else 'none'}")
    print(f"Next deadline:    {next_gw.get('deadline_time') if next_gw else 'n/a'}")
    print(f"Fixtures cached:  {len(fixtures)}")
    print(f"Gameweeks with fixtures: {matrix.gameweeks()[:5]}... "
          f"(total {len(matrix.gameweeks())})")

    # ── Difficulty window example ───────────────────────────────────────
    # Team difficulty over the next 4 gameweeks from next_gw.
    for team_id, team_name in [(1, "Arsenal"), (2, "Aston Villa"), (11, "Liverpool")]:
        window = matrix.difficulty_window(team_id, 4)
        print(f"{team_name} (team {team_id}) next-4GW avg FDR: "
              f"{window:.2f}" if window else f"{team_name}: no fixture data")

    # ── Blank / double signals for the next few gameweeks ───────────────
    all_teams = sorted({f.team_h for f in fixtures} | {f.team_a for f in fixtures})
    dbl = matrix.doubles()
    blk = matrix.blanks(team_ids=all_teams)
    print("\nDouble gameweeks (next 5):")
    for gw in sorted(dbl)[:5]:
        print(f"  GW{gw}: teams with 2 fixtures -> {dbl[gw]}")
    print("Blank gameweeks (next 5):")
    for gw in sorted(blk)[:5]:
        print(f"  GW{gw}: teams with 0 fixtures -> {blk[gw]}")

    # ── What is missing without the authenticated session ───────────────
    print("\n=== MISSING without /my-team/ (authenticated) ===")
    print("- Current 15-man squad (player ids, purchase & selling prices)")
    print("- Bank balance (£m)")
    print("- Free transfers remaining")
    print("- Chips still available (WC/FH/BC/TC) and chips already used")
    print("- Current gameweek picks / starting XI")
    print("-> These come from /my-team/{entry_id}/ via the Playwright session "
          "(SessionManager, Day 4). Everything above is public data.")

    # Cache sanity: confirm bootstrap + fixtures are on disk.
    print("\n=== CACHE STATE ===")
    for endpoint in ("bootstrap-static/", "fixtures/"):
        present = cache.has(endpoint)
        age = cache.age(endpoint)
        age_str = f"{age:.0f}s" if age is not None else "n/a"
        print(f"{endpoint} cached: {present} (age {age_str})")


if __name__ == "__main__":
    main()
