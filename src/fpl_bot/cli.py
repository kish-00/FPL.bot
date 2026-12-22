"""Command-line interface for FPL.bot.

Usage:
    python -m fpl_bot.cli single-period --budget 100
    python -m fpl_bot.cli goalkeeper
"""

from __future__ import annotations

import argparse
import sys

from .config import FPLConfig
from .data import get_merged_data
from .optimization import solve_goalkeeper_selection, solve_single_period_fpl


def cmd_single_period(args: argparse.Namespace) -> int:
    """Run the single-period FPL squad optimization."""
    config = FPLConfig.from_env()
    budget = args.budget if args.budget is not None else config.budget

    data = get_merged_data(config)
    merged = data["merged_data"]
    next_gw = data["next_gw"]

    print(f"FPL single-period optimizer (gameweek {next_gw})")
    print(f"  Budget: £{budget:.1f}m")
    print(f"  Players available: {len(merged)}")
    print(f"  Teams: {data['team_data'].shape[0]}")
    print(f"  Element types: {data['type_data'].shape[0]}")

    result = solve_single_period_fpl(
        merged_data=merged,
        team_data=data["team_data"],
        type_data=data["type_data"],
        budget=budget,
        solver=config.solver,
    )

    if "error" in result:
        print(f"  Error: {result['error']}")
        return 1

    print(f"\n  Squad ({len(result['squad'])} players):")
    for pid in result["squad"]:
        row = merged.loc[pid]
        print(
            f"    - {row.get('web_name', pid)} "
            f"(£{row.get('now_cost', 0)/10:.1f}, "
            f"{row.get('element_type', '?')}, "
            f"{row.get('team', '?')})"
        )

    print(f"\n  Starting XI ({len(result['lineup'])} players):")
    for pid in result["lineup"]:
        row = merged.loc[pid]
        print(f"    - {row.get('web_name', pid)}")

    print(f"\n  Captain: {result['captain']}")
    print(f"  Vice-captain: {result['vicecaptain']}")
    print(f"  Objective (expected points): {result['objective']}")

    return 0


def cmd_goalkeeper(args: argparse.Namespace) -> int:
    """Run the goalkeeper selection optimization."""
    config = FPLConfig.from_env()

    data = get_merged_data(config)
    merged = data["merged_data"]

    # Filter to goalkeepers (element_type == 1)
    gk_candidates = merged[merged["element_type"] == 1].copy()

    print("Goalkeeper selection optimizer")
    print(f"  GK budget: £{config.budget / 10:.1f}m")
    print(f"  GK candidates: {len(gk_candidates)}")

    result = solve_goalkeeper_selection(
        gk_candidates=gk_candidates,
        budget_for_gk=config.budget / 10,
        solver=config.solver,
    )

    if "error" in result:
        print(f"  Error: {result['error']}")
        return 1

    starter = result["starter"]
    bench = result["bench"]

    if starter:
        row = merged.loc[starter]
        print(f"\n  Starting GK: {row.get('web_name', starter)} (£{row.get('now_cost', 0)/10:.1f})")
    if bench:
        row = merged.loc[bench]
        print(f"  Bench GK: {row.get('web_name', bench)} (£{row.get('now_cost', 0)/10:.1f})")
    print(f"  Objective: {result['objective']}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fpl-bot", description="FPL.bot CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("single-period", help="Single-period squad optimization")
    sp.add_argument("--budget", type=float, default=None, help="Squad budget in £m (default: 100.0)")
    sp.set_defaults(func=cmd_single_period)

    gk = sub.add_parser("goalkeeper", help="Goalkeeper selection problem")
    gk.set_defaults(func=cmd_goalkeeper)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
