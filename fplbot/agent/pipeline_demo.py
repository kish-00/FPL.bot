"""Phase 1 dry-run pipeline (Day 8, Milestone M1).

One command from the live FPL API to an optimal squad through the adapter:

  refresh cache -> build fixture-difficulty matrix -> run optimizer adapter
  -> print squad, bench, cost, transfers, hit cost.

No authenticated session is required for this demo: the current squad is the
first 15 players from bootstrap (a placeholder), and buy candidates are the
next best players by ep_next. This proves the observe -> adapter -> act seam
end to end before the agent logic layers are added in Phase 2.
"""

from __future__ import annotations

from fplbot.agent.fixtures import build_matrix
from fplbot.agent.optimizer_adapter import Candidates, SquadView, solve_week
from fplbot.data.fetcher import fetch_fixtures, fetch_players


def run() -> None:
    players = fetch_players()
    fixtures = fetch_fixtures()
    matrix = build_matrix(fixtures)

    # Placeholder current squad: a reasonable 15 from bootstrap (placeholder
    # until Day 4's SessionManager supplies the real /my-team/ squad).
    squad = players[:15]
    squad_ids = {p.id for p in squad}

    # Buy candidates: best ep_next players not already in the squad, drawn
    # from across all teams so the pool stays feasible under max-3-per-team.
    buy_pool = sorted(
        (p for p in players if p.id not in squad_ids),
        key=lambda p: p.ep_next,
        reverse=True,
    )[:25]

    view = SquadView(
        squad=squad,
        bank=100.0,
        free_transfers=2,
        price_map={p.id: p.price for p in players},
        gameweek=17,
    )
    candidates = Candidates(buy=buy_pool, sell=[])

    plan = solve_week(view, candidates)

    print("=== M1 Dry-Run: live API -> optimal squad via adapter ===")
    print(f"Gameweek: {plan.gameweek} | Solver: {plan.solver_status} "
          f"({plan.solve_time_seconds}s) | Objective: {plan.objective}")
    print(f"Transfers: {len(plan.transfers)} | Hit cost: {plan.hit_cost} pts")
    print(f"Squad cost: £{sum(p.price for p in plan.squad_15)}m")

    print("\nStarting XI:")
    by_pos = {"GK": [], "DEF": [], "MID": [], "FWD": []}
    for p in plan.squad_15:
        by_pos[p.position].append(p)  # type: ignore[arg-type]
    formation = (1, 4, 4, 2)
    for pos, count in zip(["GK", "DEF", "MID", "FWD"], formation, strict=True):
        for p in by_pos[pos][:count]:
            print(f"  {p.web_name:14} {p.position:3} {p.team_name:12} £{p.price:>4} "
                  f"ep={p.ep_next}")

    print("\nBench:")
    # bench = squad members not in starting XI by formation order
    starting_ids = set()
    for pos, count in zip(["GK", "DEF", "MID", "FWD"], formation, strict=True):
        for p in by_pos[pos][:count]:
            starting_ids.add(p.id)
    bench = [p for p in plan.squad_15 if p.id not in starting_ids]
    for p in bench:
        print(f"  {p.web_name:14} {p.position:3} {p.team_name:12} £{p.price:>4}")

    print("\nTransfers recommended:")
    if plan.transfers:
        for t in plan.transfers:
            print(f"  OUT {t.player_out.web_name:14} (£{t.player_out.price}) "
                  f"-> IN {t.player_in.web_name:14} (£{t.player_in.price}) "
                  f"delta £{t.cost_delta:+.1f}")
    else:
        print("  HOLD (no change)")

    print("\nDifficulty window (next 4 GW) for Arsenal (team 1): "
          f"{matrix.difficulty_window(1, 4)}")


if __name__ == "__main__":
    run()
