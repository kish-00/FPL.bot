"""Print the chip signals table for the next five gameweeks (Day 13).

Uses live FPL fixtures and a placeholder squad (first 15 players from
bootstrap) to compute is_double/is_blank, bench_strength, captain_ceiling
and squad_health per gameweek. Eyeball the output against the real fixture
calendar.
"""

from __future__ import annotations

from fplbot.agent.chip_signals import compute_signals, print_signals_table
from fplbot.agent.fixtures import build_matrix
from fplbot.data.fetcher import fetch_fixtures, fetch_players


def main() -> None:
    fixtures = fetch_fixtures()
    matrix = build_matrix(fixtures)
    players = fetch_players()
    squad = players[:15]  # placeholder; Day 4's SessionManager supplies real squad

    # Next five gameweeks that have fixture data.
    available_gws = matrix.gameweeks()
    next_gws = available_gws[:5]

    print("=== CHIP SIGNALS — next 5 gameweeks (live fixtures) ===")
    print("(placeholder squad = first 15 players from bootstrap)")
    signals = compute_signals(matrix, squad, next_gws)
    print_signals_table(signals)

    print("\nPolicy (see docs/chip-policy.md):")
    print("  FH -> is_blank; BC -> is_double + bench_strength;")
    print("  TC -> is_double + captain_ceiling; WC -> low squad_health + friendly run")


if __name__ == "__main__":
    main()
