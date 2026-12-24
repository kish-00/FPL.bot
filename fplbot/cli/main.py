"""Typer CLI entrypoint for FPL.bot Agentic Web Challenge.

Provides commands for running the autonomous FPL agent:
- draft: Build optimal squad
- transfers: Recommend transfers
- chips: Optimize chip timing
- captain: Recommend captain/vice-captain
- full: Complete end-to-end agent workflow
"""

from __future__ import annotations

from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

app = typer.Typer(
    name="fplbot",
    help="Fantasy Premier League Agentic Web Challenge Entry",
)
console = Console()


@app.command()
def draft(
    budget: float = typer.Option(100.0, help="Squad budget in millions"),
    use_ml: bool = typer.Option(True, help="Use ML predictions instead of FPL ep_next"),
    gameweek: Optional[int] = typer.Option(None, help="Target gameweek"),
) -> None:
    """Build optimal FPL draft squad using the agent."""
    from fplbot.agents.draft_agent import draft_agent

    console.print(f"[bold green]Building optimal squad (budget: £{budget}m)...[/bold green]")
    result = draft_agent(budget=budget, use_ml=use_ml, horizon_gw=gameweek)

    console.print(f"\n[bold]Total Expected Points:[/bold] {result['total_xp']}")
    console.print(f"[bold]Total Cost:[/bold] £{result['total_cost']}m")
    console.print(f"[bold]Captain:[/bold] {result['captain']}")
    console.print(f"[bold]Vice-Captain:[/bold] {result['vice_captain']}")
    console.print(f"[bold]Solver:[/bold] {result['solver_status']} ({result['solve_time_seconds']}s)")

    table = Table(title="Optimal Squad")
    table.add_column("Player", style="cyan")
    table.add_column("Position", style="magenta")
    table.add_column("Team", style="green")
    table.add_column("Price", style="yellow")
    table.add_column("Form", style="blue")
    table.add_column("xP", style="red")

    for p in result["squad"]:
        table.add_row(
            p["name"],
            p["position"],
            p["team"],
            f"£{p['price']}",
            f"{p['form']}",
            f"{p['xP']}",
        )

    console.print(table)


@app.command()
def transfers(
    gameweek: int = typer.Argument(help="Target gameweek number"),
    max_transfers: int = typer.Option(2, help="Maximum transfers to recommend"),
) -> None:
    """Recommend optimal transfers for a gameweek."""
    from fplbot.data.fetcher import fetch_players
    from fplbot.agents.transfer_agent import recommend_transfers

    console.print(f"[bold green]Analyzing transfers for Gameweek {gameweek}...[/bold green]")

    players = fetch_players()
    result = recommend_transfers(
        current_squad=players[:15],  # Use first 15 as placeholder squad
        gameweek=gameweek,
        max_transfers=max_transfers,
    )

    console.print(f"\n[bold]Gameweek:[/bold] {result['gameweek']}")
    console.print(f"[bold]Expected Points Gain:[/bold] {result['expected_points_gain']}")
    console.print(f"[bold]Cost Delta:[/bold] £{result['total_cost_delta']}m")

    if result["transfers_out"]:
        console.print("\n[bold red]TRANSFER OUT:[/bold red]")
        for t in result["transfers_out"]:
            console.print(f"  {t['player']} ({t['team']}) - {t['reason']}")

    if result["transfers_in"]:
        console.print("\n[bold green]TRANSFER IN:[/bold green]")
        for t in result["transfers_in"]:
            console.print(f"  {t['player']} ({t['team']}) - {t['reason']}")

    if result["wildcard_recommendation"]:
        wr = result["wildcard_recommendation"]
        console.print(f"\n[bold yellow]Wildcard:[/bold yellow] {wr['rationale']}")


@app.command()
def chips() -> None:
    """Optimize chip timing across the season."""
    from fplbot.agents.chip_agent import optimize_chip_timing

    console.print("[bold green]Analyzing chip timing across 38 gameweeks...[/bold green]")
    result = optimize_chip_timing()

    overall = result.get("overall_recommendation", {})
    console.print(f"\n[bold]Priority Order:[/bold] {', '.join(overall.get('priority_order', []))}")
    console.print(f"[bold]Total Expected Boost:[/bold] {overall.get('total_expected_boost', 0)}")

    for chip, info in result.items():
        if chip == "overall_recommendation":
            continue
        console.print(f"\n[bold]{chip}:[/bold]")
        console.print(f"  Gameweek: {info['gameweek']}")
        console.print(f"  Expected Boost: {info['expected_boost']}")
        console.print(f"  Rationale: {info['rationale']}")


@app.command()
def captain(
    gameweek: int = typer.Argument(help="Target gameweek number"),
) -> None:
    """Recommend captain/vice-captain for a gameweek."""
    from fplbot.data.fetcher import fetch_players
    from fplbot.agents.captain_agent import recommend_captain

    console.print(f"[bold green]Analyzing captain options for Gameweek {gameweek}...[/bold green]")

    players = fetch_players()
    result = recommend_captain(gameweek=gameweek, all_players=players)

    cap = result["captain"]
    vc = result["vice_captain"]

    if cap:
        console.print(f"\n[bold]Captain:[/bold] {cap['player']} ({cap['team']})")
        console.print(f"  Score: {cap['captain_score']} | Expected: {cap['expected_points']} pts")
        console.print(f"  Rationale: {cap['rationale']}")

    if vc:
        console.print(f"\n[bold]Vice-Captain:[/bold] {vc['player']} ({vc['team']})")
        console.print(f"  Score: {vc['captain_score']} | Expected: {vc['expected_points']} pts")

    if result["alternatives"]:
        console.print("\n[bold]Alternatives:[/bold]")
        for alt in result["alternatives"]:
            console.print(f"  {alt['player']} ({alt['team']}) - score {alt['captain_score']}")


@app.command()
def full(
    gameweek: int = typer.Argument(help="Target gameweek number"),
    budget: float = typer.Option(100.0, help="Squad budget"),
) -> None:
    """Run full end-to-end agent workflow."""
    console.print(Panel.fit(
        f"[bold green]FPL Agent - Full Workflow[/bold green]\n"
        f"Gameweek: {gameweek} | Budget: £{budget}m",
        title="Agentic Web Challenge Entry",
    ))

    # Phase 1: Squad optimization
    console.print("\n[bold blue]PHASE 1:[/bold blue] Squad Optimization")
    from fplbot.agents.draft_agent import draft_agent
    squad_result = draft_agent(budget=budget, use_ml=True, horizon_gw=gameweek)
    console.print(f"  Squad: {squad_result['total_xp']} xP, £{squad_result['total_cost']}m")

    # Phase 2: Transfers
    console.print("\n[bold blue]PHASE 2:[/bold blue] Transfer Recommendations")
    from fplbot.agents.transfer_agent import recommend_transfers
    from fplbot.data.fetcher import fetch_players
    players = fetch_players()
    transfer_result = recommend_transfers(
        current_squad=players[:15],
        gameweek=gameweek,
        max_transfers=2,
    )
    console.print(f"  {len(transfer_result['transfers_in'])} IN / {len(transfer_result['transfers_out'])} OUT")
    console.print(f"  Expected Gain: {transfer_result['expected_points_gain']} EP")

    # Phase 3: Chips
    console.print("\n[bold blue]PHASE 3:[/bold blue] Chip Timing")
    from fplbot.agents.chip_agent import optimize_chip_timing
    chip_result = optimize_chip_timing()
    overall = chip_result.get("overall_recommendation", {})
    console.print(f"  Priority: {', '.join(overall.get('priority_order', []))}")

    # Phase 4: Captain
    console.print("\n[bold blue]PHASE 4:[/bold blue] Captain Selection")
    from fplbot.agents.captain_agent import recommend_captain
    captain_result = recommend_captain(gameweek=gameweek, all_players=players)
    if captain_result["captain"]:
        console.print(f"  Captain: {captain_result['captain']['player']}")
        console.print(f"  Expected: {captain_result['captain']['expected_points']} pts")

    console.print("\n[bold green]Agent workflow complete![/bold green]")


if __name__ == "__main__":
    app()
