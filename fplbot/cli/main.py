"""Typer CLI entrypoint for FPL.bot Agentic Web Challenge.

Provides commands for running the autonomous FPL agent:
- draft: Build optimal squad
- transfers: Recommend transfers
- chips: Optimize chip timing
- captain: Recommend captain/vice-captain
- full: Complete end-to-end agent workflow
"""

from __future__ import annotations

import os

import requests
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from fplbot.core.models import Player

app = typer.Typer(
    name="fplbot",
    help="Fantasy Premier League Agentic Web Challenge Entry",
)

agent_app = typer.Typer(
    name="agent",
    help="Autonomous agent commands: plan, run, status",
)
app.add_typer(agent_app, name="agent")
console = Console()


@app.command()
def draft(
    budget: float = typer.Option(100.0, help="Squad budget in millions"),
    use_ml: bool = typer.Option(False, help="Use ML predictions instead of FPL ep_next"),
    gameweek: int | None = typer.Option(None, help="Target gameweek"),
) -> None:
    """Build optimal FPL draft squad using the agent."""
    from fplbot.agent.cli_compat import draft_agent

    console.print(f"[bold green]Building optimal squad (budget: £{budget}m)...[/bold green]")
    result = draft_agent(budget=budget, use_ml=use_ml, horizon_gw=gameweek)

    console.print(f"\n[bold]Total Expected Points:[/bold] {result['total_xp']}")
    console.print(f"[bold]Total Cost:[/bold] £{result['total_cost']}m")
    console.print(f"[bold]Captain:[/bold] {result['captain']}")
    console.print(f"[bold]Vice-Captain:[/bold] {result['vice_captain']}")
    console.print(
        f"[bold]Solver:[/bold] {result['solver_status']} ({result['solve_time_seconds']}s)"
    )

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


def _fetch_real_squad(
    entry_id: int,
    all_players: list[Player],
    gameweek: int,
) -> tuple[list[Player], int]:
    """Read picks from the public /entry/{id}/event/{gw}/picks/ endpoint
    and resolve them to Player objects.

    Tries the target gameweek first; if that has no picks yet (future GW),
    falls back to the entry's current_event picks (latest completed GW).
    Requires no authentication cookies (issue #11 — never fabricate a phantom squad).

    Returns
    -------
    (squad, picks_gw) : tuple[list[Player], int]
        The resolved squad and the gameweek whose picks were used.
    """
    import requests

    base = "https://fantasy.premierleague.com/api"
    headers = {"Accept": "application/json", "User-Agent": "fplbot/0.1.0"}

    def _picks_for(gw: int) -> list[dict]:
        url = f"{base}/entry/{entry_id}/event/{gw}/picks/"
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code == 404:
            return []
        if resp.status_code != 200:
            raise RuntimeError(
                f"/entry/{entry_id}/event/{gw}/picks/ returned HTTP {resp.status_code}"
            )
        return resp.json().get("picks") or []

    def _transfers_for_gameweek(gw: int) -> list[dict]:
        """Transfers already made for a specific gameweek.

        /entry/{id}/transfers/ returns the full season history. We only
        want transfers whose event is ``gw`` — those are pending transfers
        made pre-deadline that aren't yet reflected in any GW's picks.
        Only consulted on the fallback path (target GW has no picks yet).
        """
        url = f"{base}/entry/{entry_id}/transfers/"
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code != 200:
            return []
        data = resp.json()
        if isinstance(data, dict):
            current = data.get("current") or []
        else:
            current = data if isinstance(data, list) else []
        return [
            t
            for t in current
            if t.get("element_in") and t.get("element_out") and t.get("event") == gw
        ]

    # ── Try the target gameweek first ──────────────────────────────
    picks = _picks_for(gameweek)
    picks_gw = gameweek

    # ── Fall back to the entry's current event (latest completed GW) ──
    if not picks:
        try:
            entry_resp = requests.get(f"{base}/entry/{entry_id}/", headers=headers, timeout=20)
            if entry_resp.status_code == 200:
                current_event = entry_resp.json().get("current_event")
                if current_event and current_event != gameweek:
                    picks = _picks_for(current_event)
                    picks_gw = current_event
        except Exception:
            # Entry info unavailable — fall through with whatever picks we have.
            pass

    if not picks:
        raise RuntimeError(
            f"No picks found for entry {entry_id} at GW {gameweek} or current event"
        )

    picked_ids = {p["element"] for p in picks}
    player_map = {p.id: p for p in all_players}
    actual_squad = [player_map[pid] for pid in picked_ids if pid in player_map]

    # ── Apply pending transfers for the target gameweek ───────────────
    # Picks already reflect every transfer up to and including picks_gw.
    # Only on the fallback path (picks_gw < gameweek) do we need to apply
    # transfers made between picks_gw and the target gameweek.
    if picks_gw != gameweek:
        for t in _transfers_for_gameweek(gameweek):
            out_id = t.get("element_out")
            in_id = t.get("element_in")
            if out_id and out_id in picked_ids:
                picked_ids.discard(out_id)
                actual_squad = [p for p in actual_squad if p.id != out_id]
            if in_id and in_id in player_map and in_id not in picked_ids:
                picked_ids.add(in_id)
                actual_squad.append(player_map[in_id])

    if len(actual_squad) < 11:
        msg = f"Only {len(actual_squad)} squad players resolved from {len(picked_ids)} picks"
        raise RuntimeError(msg)
    return actual_squad, picks_gw


def _squad_for_entry(
    entry_id: int, all_players: list[Player], gameweek: int
) -> tuple[list[Player], int]:
    """Fetch the real entry squad for a gameweek from the public FPL picks endpoint.

    Tries the target gameweek's picks first; falls back to the entry's
    current_event picks (latest completed GW) when the target GW has no
    picks yet (pre-deadline planning). Resolves picks to Player objects.
    Raises typer.Exit if the squad cannot be resolved, so the CLI never
    recommends transfers for a phantom squad (issue #11).

    Returns
    -------
    (squad, picks_gw) : tuple[list[Player], int]
    """
    try:
        return _fetch_real_squad(entry_id, all_players, gameweek)
    except Exception as exc:
        console.print(
            f"[red]Could not fetch real squad for entry {entry_id}: {exc}[/red]\n"
            f"  Use 'fplbot agent plan --entry-id {entry_id}' instead "
            f"(degrades gracefully with a placeholder-squad warning)."
        )
        raise typer.Exit(code=1) from exc


@app.command()
def transfers(
    gameweek: int = typer.Argument(help="Target gameweek number"),
    max_transfers: int = typer.Option(2, help="Maximum transfers to recommend"),
    entry_id: int | None = typer.Option(None, "--entry-id", help="FPL entry id (required)"),
) -> None:
    """Recommend optimal transfers for a gameweek."""
    if entry_id is None:
        raise typer.BadParameter("--entry-id is required")

    from fplbot.agent.cli_compat import recommend_transfers
    from fplbot.data.fetcher import fetch_players

    console.print(f"[bold green]Analyzing transfers for Gameweek {gameweek}...[/bold green]")

    # entry_id is required above; use the real entry squad. _squad_for_entry
    # exits with a clear message if authentication fails (no phantom squad).
    players = fetch_players()
    current_squad, picks_gw = _squad_for_entry(entry_id, players, gameweek)
    console.print(f"  Squad from GW {picks_gw} picks")
    result = recommend_transfers(
        current_squad=current_squad,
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
    from fplbot.agent.cli_compat import optimize_chip_timing
    from fplbot.data.fetcher import fetch_gameweeks

    # Only consider chips for the current gameweek onwards — chips cannot
    # be played in past gameweeks.
    gameweeks = fetch_gameweeks()
    current_gw = next((gw.id for gw in gameweeks if gw.is_current), 1)

    console.print(
        f"[bold green]Analyzing chip timing across GW{current_gw}–38...[/bold green]"
    )
    result = optimize_chip_timing(current_gw=current_gw)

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
    entry_id: int | None = typer.Option(None, "--entry-id", help="FPL entry id (required)"),
) -> None:
    """Recommend captain/vice-captain for a gameweek."""
    if entry_id is None:
        raise typer.BadParameter("--entry-id is required")

    from fplbot.agent.cli_compat import recommend_captain
    from fplbot.data.fetcher import fetch_players

    console.print(f"[bold green]Analyzing captain options for Gameweek {gameweek}...[/bold green]")

    # entry_id is required above; use the real entry squad so captaincy is
    # personal to the entry instead of game-wide. _squad_for_entry exits with
    # a clear message if authentication fails (no phantom squad).
    players = fetch_players()
    current_squad, picks_gw = _squad_for_entry(entry_id, players, gameweek)
    console.print(f"  Squad from GW {picks_gw} picks")

    result = recommend_captain(gameweek=gameweek, current_squad=current_squad)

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
    entry_id: int | None = typer.Option(None, "--entry-id", help="FPL entry id (required)"),
) -> None:
    """Run full end-to-end agent workflow."""
    if entry_id is None:
        raise typer.BadParameter("--entry-id is required")
    console.print(
        Panel.fit(
            f"[bold green]FPL Agent - Full Workflow[/bold green]\n"
            f"Gameweek: {gameweek} | Budget: £{budget}m",
            title="Agentic Web Challenge Entry",
        )
    )

    # Phase 1: Squad optimization
    console.print("\n[bold blue]PHASE 1:[/bold blue] Squad Optimization")
    from fplbot.agent.cli_compat import draft_agent

    squad_result = draft_agent(budget=budget, use_ml=False, horizon_gw=gameweek)
    console.print(f"  Squad: {squad_result['total_xp']} xP, £{squad_result['total_cost']}m")

    # Phase 2: Transfers
    console.print("\n[bold blue]PHASE 2:[/bold blue] Transfer Recommendations")
    from fplbot.agent.cli_compat import recommend_transfers
    from fplbot.data.fetcher import fetch_players

    players = fetch_players()
    current_squad, picks_gw = _squad_for_entry(entry_id, players, gameweek)
    console.print(f"  Squad from GW {picks_gw} picks")
    transfer_result = recommend_transfers(
        current_squad=current_squad,
        gameweek=gameweek,
        max_transfers=2,
    )
    console.print(
        f"  {len(transfer_result['transfers_in'])} IN / {len(transfer_result['transfers_out'])} OUT"
    )
    console.print(f"  Expected Gain: {transfer_result['expected_points_gain']} EP")

    # Phase 3: Chips
    console.print("\n[bold blue]PHASE 3:[/bold blue] Chip Timing")
    from fplbot.agent.cli_compat import optimize_chip_timing
    from fplbot.data.fetcher import fetch_gameweeks

    gameweeks = fetch_gameweeks()
    current_gw = next((gw.id for gw in gameweeks if gw.is_current), 1)
    chip_result = optimize_chip_timing(current_gw=current_gw)
    overall = chip_result.get("overall_recommendation", {})
    console.print(f"  Priority: {', '.join(overall.get('priority_order', []))}")

    # Phase 4: Captain — use the Phase 2 squad so captaincy is personal
    # to the entry, not game-wide.
    console.print("\n[bold blue]PHASE 4:[/bold blue] Captain Selection")
    from fplbot.agent.cli_compat import recommend_captain

    captain_result = recommend_captain(gameweek=gameweek, current_squad=current_squad)
    if captain_result["captain"]:
        console.print(f"  Captain: {captain_result['captain']['player']}")
        console.print(f"  Expected: {captain_result['captain']['expected_points']} pts")

    console.print("\n[bold green]Agent workflow complete![/bold green]")


@agent_app.command()
def plan(
    entry_id: int | None = typer.Option(None, help="FPL entry id"),
    gameweek: int | None = typer.Option(None, help="Target gameweek"),
    confirm: bool = typer.Option(False, "--confirm", help="Enable write/publish"),
) -> None:
    """Run the agent loop and publish the plan to the public Worker."""
    from fplbot.agent.guardrails import Guardrails
    from fplbot.agent.orchestrator import Orchestrator

    guardrails = Guardrails(dry_run=not confirm, confirm=confirm)

    orch = Orchestrator(entry_id=entry_id, guardrails=guardrails)
    draft = orch.run(gameweek=gameweek)

    console.print(f"\n[bold]Agent plan — Gameweek {draft.gameweek}[/bold]")
    console.print(f"Chip: {draft.chip.chip or 'hold'} (GW {draft.chip.gameweek})")
    console.print(f"Captain: {draft.captain.player.web_name if draft.captain else 'none'}")
    console.print(f"Transfers: {len(draft.transfers)}")

    # Explicit skip kind (set by the orchestrator's idempotent short-circuit).
    # A skip must never overwrite the plan previously published to the Worker.
    is_skip = draft.kind == "skip"

    if is_skip:
        console.print(
            "[yellow]Idempotent skip: gameweek already processed — plan not "
            "published (previous plan stays live on the Worker). "
            "See journal for the skip record.[/yellow]"
        )
    elif not guardrails.write_enabled:
        console.print(
            "[yellow]Dry-run mode: plan computed but not published. "
            "Use --confirm to publish.[/yellow]"
        )
    else:
        # Refuse to publish a placeholder-squad plan — it is not the user's
        # real team and publishing it would mislead anyone reading /api/plan
        # (issue #11).
        if draft.placeholder_squad:
            console.print(
                "[red]Refusing to publish: plan was computed from a "
                "placeholder squad (no authenticated session available). "
                "Run with --entry-id to use your real squad, or use "
                "dry-run mode without --confirm.[/red]"
            )
            raise typer.Exit(code=1)

        # Publish URL must come from the environment — no hardcoded fallback
        # to an author-owned Worker (issue #31).
        publish_url = os.environ.get("FPLBOT_PUBLISH_URL")
        if not publish_url:
            console.print(
                "[red]Refusing to publish: FPLBOT_PUBLISH_URL is not set. "
                "Set it to the public Worker API URL and re-run with "
                "--confirm.[/red]"
            )
            raise typer.Exit(code=1)

        # Bearer token is required for authenticated write endpoints.
        token = os.environ.get("FPLBOT_API_TOKEN")
        if not token:
            console.print(
                "[red]Refusing to publish: FPLBOT_API_TOKEN is not set. "
                "Set it to the Worker's shared secret and re-run with "
                "--confirm.[/red]"
            )
            raise typer.Exit(code=1)

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        }
        try:
            chip_payload = None
            if draft.chip and draft.chip.chip:
                chip_payload = {
                    "chip": draft.chip.chip,
                    "gameweek": draft.chip.gameweek,
                    "why": draft.chip.why,
                    "expected_value": draft.chip.expected_value,
                    "baseline_value": draft.chip.baseline_value,
                    "uplift": draft.chip.uplift,
                }
            captain_payload = None
            if draft.captain:
                captain_payload = {
                    "player": draft.captain.player.web_name,
                    "score": draft.captain.score,
                    "rationale": draft.captain.rationale,
                }
            transfers_payload = [
                {
                    "player_out": t.player_out.web_name,
                    "player_in": t.player_in.web_name,
                    "cost_delta": t.cost_delta,
                }
                for t in draft.transfers
            ]
            resp = requests.post(
                f"{publish_url}/api/plan",
                json={
                    "gameweek": draft.gameweek,
                    "entry_id": entry_id,
                    "placeholder_squad": draft.placeholder_squad,
                    "chip": chip_payload,
                    "captain": captain_payload,
                    "transfers": transfers_payload,
                    "chips_remaining": draft.chips_remaining,
                    "rationale_summary": draft.rationale_summary,
                },
                headers=headers,
                timeout=30,
            )
            resp.raise_for_status()
            console.print("[green]Plan published to public Worker (/api/plan).[/green]")
        except Exception as exc:
            console.print(f"[red]Publish failed: {exc}[/red]")
            raise typer.Exit(code=1) from exc


@agent_app.command()
def run(
    entry_id: int | None = typer.Option(None, help="FPL entry id"),
) -> None:
    """Trigger a plan run (deprecated — use `fplbot agent plan` instead)."""
    console.print(
        "[yellow]The /api/run endpoint has been removed — the Worker is a data proxy and cannot[/yellow]\n"
        "[yellow]execute the Python agent. Use:[/yellow]\n"
        "  [green]fplbot agent plan --entry-id <id> --confirm[/green]\n"
        "to publish a plan directly to the Worker, or set up the scheduled scheduler\n"
        "for unattended operation."
    )
    raise typer.Exit(code=1)


@agent_app.command()
def status() -> None:
    """Read the latest published plan and Worker health."""
    publish_url = os.environ.get("FPLBOT_PUBLISH_URL")
    if not publish_url:
        console.print("[yellow]FPLBOT_PUBLISH_URL is not set — cannot query Worker.[/yellow]")
        return

    try:
        health = requests.get(f"{publish_url}/api/health", timeout=15).json()
        console.print(f"Worker health: {health.get('status')} ({health.get('ts')})")
    except Exception:
        console.print("[yellow]Worker health check failed[/yellow]")

    try:
        plan = requests.get(f"{publish_url}/api/plan", timeout=15).json()
        console.print("\n[bold]Latest published plan:[/bold]")
        console.print(f"  Gameweek: {plan.get('gameweek')} | Chip: {plan.get('chip') or 'none'}")
        console.print(f"  Rationale: {plan.get('rationale_summary', 'n/a')}")
    except Exception:
        console.print("[yellow]No published plan available[/yellow]")


@agent_app.command()
def outcome(
    gameweek: int = typer.Argument(help="Gameweek number to record outcome for"),
    actual_captain: str | None = typer.Option(None, "--captain", help="Actual captain player name"),
    actual_chip: str | None = typer.Option(None, "--chip", help="Actual chip used"),
    notes: str | None = typer.Option(None, "--notes", help="Free-text notes"),
) -> None:
    """Record actual gameweek outcomes for journal tracking (#36/#37).

    Call post-gameweek once actual FPL results are known, so the agent's
    predictions can be compared against reality ("last week we said X, you got Y").
    """
    from fplbot.agent.guardrails import Guardrails
    from fplbot.agent.orchestrator import Orchestrator

    orch = Orchestrator(guardrails=Guardrails())
    try:
        orch.record_outcome(
            gameweek=gameweek,
            actual_captain=actual_captain,
            actual_chip=actual_chip,
            notes=notes,
        )
        console.print(f"[green]Outcome recorded for Gameweek {gameweek}[/green]")
    except Exception as exc:
        console.print(f"[red]Failed to record outcome: {exc}[/red]")
        raise typer.Exit(code=1) from exc


if __name__ == "__main__":
    app()
