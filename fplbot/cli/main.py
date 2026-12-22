"""Command-line interface for FPL.bot using Typer."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from fplbot.config import settings
from fplbot.data.fetcher import fetch_fixtures, fetch_gameweeks, fetch_players
from fplbot.optimize.multi_gw import (
    ALL_CHIPS,
    CHIP_BENCH_BOOST,
    CHIP_FREE_HIT,
    CHIP_TRIPLE_CAPTAIN,
    CHIP_WILDCARD,
    solve_multi_gameweek,
)
from fplbot.optimize.single_period import solve_single_period

app = typer.Typer(
    name="fplbot",
    help="Fantasy Premier League optimizer — build, plan, and manage your FPL squad.",
    no_args_is_help=True,
)

console = Console()


@app.command()
def optimize(
    budget: float = typer.Option(
        settings.default_budget,
        "--budget",
        "-b",
        help="Squad budget in millions (£).",
    ),
    horizon: int = typer.Option(
        settings.default_horizon,
        "--horizon",
        "-H",
        help="Number of gameweeks to plan ahead.",
    ),
    solver: str = typer.Option(
        settings.solver,
        "--solver",
        "-s",
        help="Solver backend (cbc, etc.).",
    ),
    single: bool = typer.Option(
        False,
        "--single",
        help="Optimise a single gameweek instead of a horizon.",
    ),
    chips: str = typer.Option(
        "wildcard,freehit,bboost,tcaptain",
        "--chips",
        "-c",
        help="Comma-separated list of available chips (wildcard,freehit,bboost,tcaptain).",
    ),
    time_limit: int = typer.Option(
        180,
        "--time-limit",
        "-t",
        help="Solver time limit in seconds.",
    ),
) -> None:
    """Run the squad optimizer and print results."""
    console.print(f"[bold blue]FPL.bot[/bold blue] — optimising squad (budget=£{budget}m)")

    players = fetch_players()
    console.print(f"Loaded {len(players)} players from FPL API.")

    chip_list = [c.strip() for c in chips.split(",") if c.strip()]
    valid_chips = {CHIP_WILDCARD, CHIP_FREE_HIT, CHIP_BENCH_BOOST, CHIP_TRIPLE_CAPTAIN}
    chip_list = [c for c in chip_list if c in valid_chips]

    if single:
        result = solve_single_period(budget=budget, players=players, solver=solver)
        _print_single_result(result)
    else:
        result = solve_multi_gameweek(
            horizon=horizon,
            budget=budget,
            players=players,
            available_chips=chip_list,
            solver_time_limit=time_limit,
        )
        _print_multi_result(result)


@app.command()
def players(
    position: str | None = typer.Option(
        None,
        "--position",
        "-p",
        help="Filter by position (GK, DEF, MID, FWD).",
    ),
    max_price: float | None = typer.Option(
        None,
        "--max-price",
        help="Maximum price in millions.",
    ),
    min_xp: float | None = typer.Option(
        None,
        "--min-xp",
        help="Minimum expected points (ep_next).",
    ),
    limit: int = typer.Option(20, "--limit", "-l", help="Max number of players to show."),
) -> None:
    """Browse players with optional filters."""
    all_players = fetch_players()

    filtered = all_players
    if position:
        filtered = [p for p in filtered if p.position == position.upper()]
    if max_price is not None:
        filtered = [p for p in filtered if p.price <= max_price]
    if min_xp is not None:
        filtered = [p for p in filtered if (p.ep_next or 0) >= min_xp]

    # Sort by expected points desc
    filtered.sort(key=lambda p: (p.ep_next or 0), reverse=True)
    filtered = filtered[:limit]

    table = Table(title="FPL Players")
    table.add_column("ID", style="cyan")
    table.add_column("Name", style="bold")
    table.add_column("Pos", style="magenta")
    table.add_column("Team", style="green")
    table.add_column("Price", justify="right", style="yellow")
    table.add_column("xP", justify="right", style="blue")
    table.add_column("Form", justify="right", style="white")
    table.add_column("Own %", justify="right", style="white")

    for p in filtered:
        table.add_row(
            str(p.id),
            p.web_name,
            p.position,
            p.team_name,
            f"£{p.price:.1f}",
            f"{p.ep_next:.2f}",
            f"{p.form:.1f}",
            f"{p.selected_by_percent:.1f}",
        )

    console.print(table)


@app.command()
def gameweeks() -> None:
    """List upcoming gameweeks."""
    gws = fetch_gameweeks()
    table = Table(title="Upcoming Gameweeks")
    table.add_column("GW", style="cyan", justify="right")
    table.add_column("Name", style="bold")
    table.add_column("Deadline", style="green")
    table.add_column("Status", style="magenta")

    for gw in gws[:8]:
        status = []
        if gw.is_next:
            status.append("next")
        if gw.is_current:
            status.append("current")
        table.add_row(str(gw.id), gw.name, gw.deadline_time, ", ".join(status) or "upcoming")

    console.print(table)


@app.command()
def fixtures(team: str | None = typer.Option(None, "--team", help="Filter by team name.")) -> None:
    """List upcoming fixtures."""
    fx_list = fetch_fixtures()
    upcoming = [fx for fx in fx_list if not fx.finished][:10]

    table = Table(title="Upcoming Fixtures")
    table.add_column("GW", style="cyan", justify="right")
    table.add_column("Home", style="green")
    table.add_column("Away", style="red")
    table.add_column("Kickoff", style="blue")
    table.add_column("Diff H/A", style="magenta", justify="center")

    for fx in upcoming:
        diff = (
            f"{fx.difficulty_h}/{fx.difficulty_a}"
            if fx.difficulty_h is not None and fx.difficulty_a is not None
            else "–/–"
        )
        table.add_row(
            str(fx.gameweek),
            fx.team_h,  # type: ignore[arg-type]  # team ids; we display as-is
            fx.team_a,
            fx.kickoff_time or "TBD",
            diff,
        )

    console.print(table)


def _print_single_result(result) -> None:
    """Pretty-print a single-period OptimizationResult."""
    console.print(f"\n[bold green]Optimal Squad — {result.solver_status}[/bold green]")
    console.print(f"Total expected points: [bold]{result.total_expected_points}[/bold]")
    console.print(f"Total cost: [bold]£{result.total_cost}m[/bold]")
    console.print(f"Solve time: [bold]{result.solve_time_seconds}s[/bold]\n")

    if result.captain:
        console.print(
            f"[bold]Captain:[/bold] {result.captain.web_name} " f"({result.captain.team_name})"
        )
    if result.vice_captain:
        console.print(
            f"[bold]Vice-captain:[/bold] "
            f"{result.vice_captain.web_name} ({result.vice_captain.team_name})"
        )

    table = Table(title="Starting XI")
    table.add_column("Player", style="bold")
    table.add_column("Pos", style="magenta")
    table.add_column("Team", style="green")
    table.add_column("Price", justify="right", style="yellow")
    table.add_column("xP", justify="right", style="blue")

    for p in result.starting_11:
        is_cap = " (C)" if result.captain and p.id == result.captain.id else ""
        is_vc = " (VC)" if result.vice_captain and p.id == result.vice_captain.id else ""
        table.add_row(
            f"{p.web_name}{is_cap}{is_vc}",
            p.position,
            p.team_name,
            f"£{p.price:.1f}",
            f"{p.ep_next:.2f}",
        )

    console.print(table)

    table = Table(title="Bench")
    table.add_column("Player", style="bold")
    table.add_column("Pos", style="magenta")
    table.add_column("Price", justify="right", style="yellow")

    for p in result.bench:
        table.add_row(p.web_name, p.position, f"£{p.price:.1f}")

    console.print(table)


def _print_multi_result(result) -> None:
    """Pretty-print a MultiGWResult."""
    console.print(
        f"\n[bold green]Multi-GW Plan — "
        f"{result.horizon[0].gameweek} → {result.horizon[-1].gameweek}[/bold green]"
    )
    console.print(f"Total expected points: [bold]{result.total_expected_points}[/bold]")
    console.print(f"Solve time: [bold]{result.solve_time_seconds}s[/bold]")
    if result.chips_used:
        chips_str = ", ".join(f"{k}×{v}" for k, v in result.chips_used.items())
        console.print(f"Chips used: [bold]{chips_str}[/bold]")
    console.print()

    for plan in result.horizon:
        cap = plan.captain.web_name if plan.captain else "–"
        chip_str = f" | Chip: [bold]{plan.chip}[/bold]" if plan.chip else ""
        console.print(
            f"[bold]GW{plan.gameweek}[/bold] — "
            f"xP: {plan.expected_points:.2f} | "
            f"Cost: £{plan.total_cost:.1f} | "
            f"ITB: £{plan.itb:.1f} | "
            f"C: {cap}{chip_str}"
        )
        if plan.transfers_in:
            in_names = ", ".join(p.web_name for p in plan.transfers_in)
            out_names = ", ".join(p.web_name for p in plan.transfers_out)
            console.print(f"  Transfers: {out_names} → {in_names}")


if __name__ == "__main__":
    app()
