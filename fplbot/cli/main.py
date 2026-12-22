"""Command-line interface for FPL.bot using Typer."""

from __future__ import annotations

from typing import Any

import typer
from rich.console import Console
from rich.table import Table

from fplbot.config import settings
from fplbot.data.fetcher import fetch_fixtures, fetch_gameweeks, fetch_players
from fplbot.draft import DraftState, simulate_draft
from fplbot.ml.training import train_all_models
from fplbot.optimize.multi_gw import (
    CHIP_BENCH_BOOST,
    CHIP_FREE_HIT,
    CHIP_TRIPLE_CAPTAIN,
    CHIP_WILDCARD,
    solve_multi_gameweek,
)
from fplbot.optimize.single_period import solve_single_period
from fplbot.transfers import get_transfer_summary, recommend_transfers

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
    use_ml: bool = typer.Option(
        False,
        "--use-ml",
        help="Use ML model predictions instead of FPL ep_next.",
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
        single_result = solve_single_period(
            budget=budget, players=players, solver=solver, use_ml=use_ml
        )
        _print_single_result(single_result)
    else:
        multi_result = solve_multi_gameweek(
            horizon=horizon,
            budget=budget,
            players=players,
            available_chips=chip_list,
            solver_time_limit=time_limit,
            use_ml=use_ml,
        )
        _print_multi_result(multi_result)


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
            str(fx.team_h),  # team ids; we display as-is
            str(fx.team_a),
            fx.kickoff_time or "TBD",
            diff,
        )

    console.print(table)


def _print_single_result(result: Any) -> None:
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


def _print_multi_result(result: Any) -> None:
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


@app.command()
def train_ml(
    model_dir: str = typer.Option(
        "models",
        "--model-dir",
        "-d",
        help="Directory to save trained models.",
    ),
    save_format: str = typer.Option(
        "pkl",
        "--format",
        "-f",
        help="Model save format (pkl or onnx).",
    ),
) -> None:
    """Train all ML models (XP, minutes, price change) and save them."""
    from pathlib import Path

    console.print("[bold blue]FPL.bot ML Training[/bold blue]")
    console.print(f"Model directory: {model_dir}")
    console.print(f"Save format: {save_format}")

    metrics = train_all_models(model_dir=Path(model_dir), save_format=save_format)

    console.print("\n[bold green]Training complete![/bold green]\n")
    for model_name, model_metrics in metrics.items():
        console.print(f"[bold]{model_name}:[/bold]")
        for key, value in model_metrics.items():
            console.print(f"  {key}: {value}")
        console.print()


@app.command()
def ml_predict(
    min_xp: float = typer.Option(
        0.0,
        "--min-xp",
        help="Minimum ML predicted expected points.",
    ),
    limit: int = typer.Option(20, "--limit", "-l", help="Max players to show."),
) -> None:
    """Show ML-predicted expected points for all players."""
    import pandas as pd

    from fplbot.data.fetcher import fetch_players
    from fplbot.ml.inference import get_model_manager

    players = fetch_players()
    console.print("[bold blue]FPL.bot ML Predictions[/bold blue]")
    console.print(f"Loaded {len(players)} players\n")

    manager = get_model_manager()

    # Build DataFrame for inference
    player_rows = []
    for p in players:
        player_rows.append(
            {
                "id": p.id,
                "element_type": p.element_type,
                "team": p.team_id,
                "now_cost": p.now_cost,
                "form": p.form,
                "points_per_game": p.points_per_game,
                "ict_index": p.ict_index,
                "ep_next": p.ep_next,
                "ep_this": p.ep_this,
                "minutes": p.minutes,
                "goals_scored": p.goals_scored,
                "assists": p.assists,
                "clean_sheets": p.clean_sheets,
                "goals_conceded": p.goals_conceded,
                "bonus": p.bonus,
                "bps": p.bps,
                "influence": p.influence,
                "creativity": p.creativity,
                "threat": p.threat,
                "selected_by_percent": p.selected_by_percent,
                "transfers_in_event": p.transfers_in_event,
                "transfers_out_event": p.transfers_out_event,
                "transfers_in": p.transfers_in,
                "transfers_out": p.transfers_out,
                "chance_of_playing_next_round": (
                    p.chance_of_playing_next_round
                    if p.chance_of_playing_next_round is not None
                    else 100
                ),
                "cost_change_event": p.cost_change_event,
                "cost_change_start": p.cost_change_start,
                "status": p.status,
                "web_name": p.web_name,
                "team_name": p.team_name,
                "position": p.position,
                "price": p.price,
            }
        )
    players_df = pd.DataFrame(player_rows)

    try:
        xp_predictions = manager.predict_xp(players_df)
        players_df["ml_xp"] = xp_predictions

        # Filter and sort
        filtered = players_df[players_df["ml_xp"] >= min_xp]
        filtered = filtered.sort_values("ml_xp", ascending=False).head(limit)

        table = Table(title="ML Predicted Expected Points")
        table.add_column("Name", style="bold")
        table.add_column("Pos", style="magenta")
        table.add_column("Team", style="green")
        table.add_column("Price", justify="right", style="yellow")
        table.add_column("FPL xP", justify="right", style="blue")
        table.add_column("ML xP", justify="right", style="green")
        table.add_column("Diff", justify="right", style="white")

        for _, row in filtered.iterrows():
            diff = row["ml_xp"] - row["ep_next"]
            table.add_row(
                row["web_name"],
                row["position"],
                row["team_name"],
                f"£{row['price']:.1f}",
                f"{row['ep_next']:.2f}",
                f"{row['ml_xp']:.2f}",
                f"{diff:+.2f}",
            )

        console.print(table)
    except Exception as exc:
        console.print(f"[bold red]ML prediction failed:[/bold red] {exc}")
        console.print("Run 'fplbot train-ml' first to train models.")


@app.command()
def transfers(
    horizon: int = typer.Option(
        3,
        "--horizon",
        "-H",
        help="Number of gameweeks to plan ahead.",
    ),
    budget: float = typer.Option(
        settings.default_budget,
        "--budget",
        "-b",
        help="Squad budget in millions (£).",
    ),
    use_ml: bool = typer.Option(
        False,
        "--use-ml",
        help="Use ML model predictions instead of FPL ep_next.",
    ),
    max_transfers: int = typer.Option(
        2,
        "--max-transfers",
        "-m",
        help="Max transfers per gameweek to recommend.",
    ),
) -> None:
    """Recommend weekly transfers for your current squad.

    Requires knowing your current squad. Since the FPL API doesn't expose
    your personal squad without authentication, this uses the first 15
    players as a placeholder. Replace with your actual squad IDs.
    """
    console.print("[bold blue]FPL.bot Transfer Recommender[/bold blue]")
    console.print(
        f"Horizon: {horizon} GWs | Budget: £{budget}m | Max transfers/GW: {max_transfers}"
    )
    console.print()

    players = fetch_players()
    console.print(f"Loaded {len(players)} players from FPL API.\n")

    # Placeholder: use top 15 players as "current squad"
    # In production, this would come from FPL API authentication
    current_squad = players[:15]
    console.print("[yellow]Note:[/yellow] Using placeholder squad (top 15 players).")
    console.print("To use your actual squad, pass player IDs to this command.\n")

    result = recommend_transfers(
        current_squad=current_squad,
        horizon=horizon,
        budget=budget,
        use_ml=use_ml,
        max_transfers=max_transfers,
    )

    console.print(get_transfer_summary(result))
    console.print()

    # Show final squad
    console.print("[bold green]Final Squad after transfers:[/bold green]")
    table = Table(title="Projected Squad")
    table.add_column("Player", style="bold")
    table.add_column("Pos", style="magenta")
    table.add_column("Team", style="green")
    table.add_column("Price", justify="right", style="yellow")
    table.add_column("xP", justify="right", style="blue")

    for p in result.squad_after:
        table.add_row(
            p.web_name,
            p.position,
            p.team_name,
            f"£{p.price:.1f}",
            f"{p.ep_next:.2f}",
        )

    console.print(table)


@app.command()
def draft(
    total_teams: int = typer.Option(
        10,
        "--teams",
        "-t",
        help="Number of teams in the draft league.",
    ),
    my_team: int = typer.Option(
        1,
        "--my-team",
        "-m",
        help="Your team's draft position (1 = first pick).",
    ),
    n_rounds: int = typer.Option(
        15,
        "--rounds",
        "-r",
        help="Number of draft rounds.",
    ),
    use_ml: bool = typer.Option(
        False,
        "--use-ml",
        help="Use ML model predictions instead of FPL ep_next.",
    ),
) -> None:
    """Run a snake draft optimizer for FPL draft leagues.

    Simulates a full draft and recommends the best pick at each turn
    using value-based drafting (VBD) with positional scarcity.
    """
    console.print("[bold blue]FPL.bot Draft Optimizer[/bold blue]")
    console.print(f"Teams: {total_teams} | Your position: #{my_team} | Rounds: {n_rounds}")
    console.print()

    players = fetch_players()
    console.print(f"Loaded {len(players)} players from FPL API.\n")

    # Simulate the draft
    state = DraftState(
        total_teams=total_teams,
        my_team_id=my_team,
    )

    picks = simulate_draft(state, players, n_rounds=n_rounds)

    # Show my picks
    my_picks = [p for p in picks if p["is_my_pick"]]

    console.print(f"[bold green]Your Draft Picks (Team #{my_team}):[/bold green]\n")

    table = Table(title="My Draft Picks")
    table.add_column("Round", style="cyan", justify="right")
    table.add_column("Pick", style="cyan", justify="right")
    table.add_column("Player", style="bold")
    table.add_column("Pos", style="magenta")
    table.add_column("Team", style="green")
    table.add_column("Price", justify="right", style="yellow")
    table.add_column("xP", justify="right", style="blue")
    table.add_column("VORP", justify="right", style="green")

    total_cost = 0.0
    total_xp = 0.0
    pos_counts = {"GK": 0, "DEF": 0, "MID": 0, "FWD": 0}

    for pick in my_picks:
        total_cost += pick["price"]
        total_xp += pick["ep_next"] or 0
        pos_counts[pick["position"]] += 1

        table.add_row(
            str(pick["round"]),
            str(pick["pick_in_round"]),
            pick["player_name"],
            pick["position"],
            pick["team_name"],
            f"£{pick['price']:.1f}",
            f"{pick['ep_next']:.2f}",
            f"+{pick['vorp']:.1f}",
        )

    console.print(table)
    console.print()
    console.print(f"[bold]Total Cost:[/bold] £{total_cost:.1f}m")
    console.print(f"[bold]Total xP:[/bold] {total_xp:.1f}")
    console.print(
        f"[bold]Squad:[/bold] {pos_counts['GK']}GK {pos_counts['DEF']}DEF "
        f"{pos_counts['MID']}MID {pos_counts['FWD']}FWD"
    )
    console.print()

    # Show full draft simulation (first 5 rounds)
    console.print("[bold]Draft Simulation (first 5 rounds):[/bold]")
    early_picks = [p for p in picks if p["round"] <= 5]
    table = Table(title="Draft Board")
    table.add_column("Rd", style="cyan", justify="right")
    table.add_column("Pk", style="cyan", justify="right")
    table.add_column("Tm", style="cyan", justify="right")
    table.add_column("Player", style="bold")
    table.add_column("Pos", style="magenta")
    table.add_column("Price", justify="right", style="yellow")

    for pick in early_picks:
        marker = " ← YOU" if pick["is_my_pick"] else ""
        table.add_row(
            str(pick["round"]),
            str(pick["pick_in_round"]),
            str(pick["team_id"]),
            pick["player_name"] + marker,
            pick["position"],
            f"£{pick['price']:.1f}",
        )

    console.print(table)


if __name__ == "__main__":
    app()
